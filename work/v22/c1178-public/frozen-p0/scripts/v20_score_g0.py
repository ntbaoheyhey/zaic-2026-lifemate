"""Score completed G0 panels locally, preserving incomplete and failed evidence."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import statistics
from pathlib import Path

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def encoded_json(plan, name, group="files"):
    return json.loads(base64.b64decode(plan[group][name]))


def collect_panel(paths, ids):
    """Keep partial counts, reject duplicate/foreign IDs and never invent rows."""
    predictions, traces, artifacts = {}, {}, {}
    for path in paths:
        for target, candidate in (
            (predictions, path),
            (traces, path.with_suffix(".traces.jsonl")),
        ):
            if not candidate.exists():
                continue
            artifacts[str(candidate)] = sha(candidate)
            for row in read_jsonl(candidate):
                sid = row["id"]
                if sid not in ids or sid in target:
                    raise ValueError("Unexpected or duplicate panel ID")
                target[sid] = row
    complete = set(predictions) == set(traces) == set(ids)
    return {
        "complete": complete,
        "expected": len(ids),
        "predictions": predictions,
        "traces": traces,
        "artifacts_sha256": artifacts,
        "missing_prediction_ids": sorted(set(ids) - predictions.keys()),
        "missing_trace_ids": sorted(set(ids) - traces.keys()),
    }


def teacher_metric(panel, expected):
    """A failed teacher forward contributes zero, retaining its expected targets."""
    correct = current_correct = total = current_total = 0
    for sid, spans in expected.items():
        total += len(spans)
        current_total += sum(spans.values())
        row = panel["traces"].get(sid, {})
        observed = row.get("teacher_forced", [])
        indices = [s["message_index"] for s in observed]
        if len(indices) != len(set(indices)) or set(indices) - spans.keys():
            raise ValueError("Teacher span identity mismatch")
        for span in observed:
            if type(span.get("exact_action")) is not bool:
                raise ValueError("Teacher exact-action outcome must be boolean")
            index = span["message_index"]
            if bool(span["current"]) != spans[index]:
                raise ValueError("Teacher current-turn identity mismatch")
            correct += span["exact_action"]
            current_correct += span["exact_action"] and spans[index]
    if not total:
        raise ValueError("No expected assistant targets")
    return {
        "complete_sources": panel["complete"],
        "correct": correct,
        "targets": total,
        "exact_action_percent": 100 * correct / total,
        "current_targets": current_total,
        "current_exact_action_percent": (
            100 * current_correct / current_total if current_total else None
        ),
    }


def fit_verdict(teacher, rollout):
    if not teacher["complete_sources"] or not rollout["complete"]:
        return "INCOMPLETE"
    return (
        "PASS"
        if teacher["exact_action_percent"] >= 95 and rollout["score"] >= 85
        else "FAIL"
    )


def rollout_metric(panel, ids, root, raw, catalog, runtime):
    result = {k: v for k, v in panel.items() if k not in {"predictions", "traces"}}
    if not panel["complete"]:
        return result
    predictions = [panel["predictions"][sid] for sid in ids]
    for sid in ids:
        trace = panel["traces"][sid]
        if any(
            type(trace.get(key)) is not bool for key in ("timed_out", "execution_error")
        ):
            raise ValueError("Rollout failure outcomes must be explicit")
        if not trace["timed_out"] and not trace["execution_error"]:
            actual = [s["executed"] for s in trace.get("trace", []) if "executed" in s]
            if actual != panel["predictions"][sid]["tool_calls"]:
                raise ValueError("Actual-call trace differs from prediction")
    score = evaluate_train(
        [raw[sid] for sid in ids], predictions, catalog, runtime, root, panel["traces"]
    )
    times = [panel["traces"][sid]["elapsed_seconds"] for sid in ids]
    missing_times = [
        sid for sid in ids if panel["traces"][sid]["elapsed_seconds"] is None
    ]
    if missing_times:
        if any(
            panel["traces"][sid].get("stop_reason") != "recovered_unresolved_attempt"
            or panel["traces"][sid].get("execution_error") is not True
            or panel["traces"][sid].get("elapsed_seconds_known") is not False
            for sid in missing_times
        ):
            raise ValueError("Unknown timing requires an explicit recovered failure")
        times = [value for value in times if value is not None]
        result.update(timing_complete=False, timing_samples=len(times))
    result.update(
        score=score["score_with_recorded_timeouts"],
        timeouts=score["timeouts"],
        execution_errors=score["execution_errors"],
        mean_seconds=statistics.mean(times) if times else None,
        median_seconds=statistics.median(times) if times else None,
        details=score["details"],
    )
    return result


def score(job, collected, root, output, repo):
    if output.exists():
        raise ValueError("Keep the existing score; never overwrite a verdict")
    plan_path = repo / "kaggle/jobs" / job / "plan.local.json"
    plan = json.loads(plan_path.read_text())
    receipt_path = collected / "input-provenance.json"
    if not receipt_path.exists():
        result = {"job": job, "status": "SETUP_INCOMPLETE", "evidence": str(collected)}
        output.mkdir(parents=True)
        atomic_json(output / "report.json", result)
        return result
    receipt = json.loads(receipt_path.read_text())
    if receipt["job"] != job or receipt["plan_sha256"] != sha(plan_path):
        raise ValueError("Remote job/plan provenance mismatch")
    pins = plan.get("pins", plan.get("file_pins"))
    if receipt.get("file_pins", receipt.get("source_sha256")) != pins:
        raise ValueError("Remote source pins mismatch")
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    runtime, catalog = load_runtime(root, "train"), tools_from_catalog(root, "train")
    result = {"job": job, "plan_sha256": sha(plan_path), "panels": {}}
    if plan.get("r2_spec", {}).get("evaluation_policy") == "v20-g0-r":
        h50 = encoded_json(plan, "config.json", "gold_files")["panels"]["h50"]
        a152 = json.loads((repo / "outputs/dev-ab.json").read_text())["partitions"][
            "dev-A"
        ]
        for arm in ("a100", "a035"):
            for name, ids in (("a152", a152), ("h50", h50)):
                panel = collect_panel(
                    [collected / arm / name / "predictions.jsonl"], ids
                )
                result["panels"][arm + "-" + name] = rollout_metric(
                    panel, ids, root, raw, catalog, runtime
                )
        result["status"] = (
            "MEASURED"
            if all(p["complete"] for p in result["panels"].values())
            else "INCOMPLETE"
        )
        result["promotion"] = False
    else:
        cfg = encoded_json(plan, "bundle/evaluation/config.json")
        arm = encoded_json(plan, "bundle/config.json")["variant"]
        prepared = repo / "outputs/handoff/v20/g0-data-03" / (arm + ".jsonl")
        rows = read_jsonl(prepared)
        expected = {
            r["id"]: {
                s["message_index"]: s["message_index"] >= r["first_current_message"]
                for s in r["spans"]
            }
            for r in rows
        }
        teacher = collect_panel(
            [collected / f"shard-{i}/teacher-forced.jsonl" for i in (0, 1)],
            list(expected),
        )
        result["teacher_forced"] = teacher_metric(teacher, expected)
        for name, ids in cfg["panels"].items():
            panel = collect_panel(
                [collected / f"shard-{i}" / (name + ".jsonl") for i in (0, 1)], ids
            )
            result["panels"][name] = rollout_metric(
                panel, ids, root, raw, catalog, runtime
            )
        result["status"] = fit_verdict(
            result["teacher_forced"], result["panels"]["train100"]
        )
        result["speed_scope"] = (
            "A152 gold text only; audio end-to-end speed remains unmeasured"
        )
        training = collected / "fit/training.json"
        result["training"] = (
            json.loads(training.read_text()) if training.exists() else None
        )
    output.mkdir(parents=True)
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True)
    for name in ("collected", "root", "output", "repo"):
        parser.add_argument("--" + name, type=Path, required=True)
    a = parser.parse_args()
    result = score(a.job, a.collected, a.root, a.output, a.repo)
    print(json.dumps({"job": a.job, "status": result["status"]}))


if __name__ == "__main__":
    main()

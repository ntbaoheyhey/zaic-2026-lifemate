"""Frozen v13 panels, source-paired proxy scoring and D3 error groups (CPU)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from diagnose_runs import paired_bootstrap, percentile
from diagnose_v10 import classify
from submission_entrypoint import validate_predictions

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json, timestamp

SCORER_FILES = (
    "scripts/v13_evaluate.py",
    "scripts/diagnose_runs.py",
    "scripts/diagnose_v10.py",
    "scripts/submission_entrypoint.py",
    "src/lifemate/evaluate.py",
    "src/lifemate/data.py",
)
SPLITS = Path("outputs/splits.json")
DEV = Path("outputs/dev-ab.json")
HELDOUT = Path("outputs/v8-r-agent-heldout-150-01/manifest.json")


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def unique_index(rows, ids, label):
    keys = [r["id"] for r in rows]
    if len(keys) != len(set(keys)) or len(ids) != len(set(ids)):
        raise ValueError("Duplicate source in " + label)
    if not ids or set(keys) != set(ids):
        raise ValueError("Missing or mismatched sources in " + label)
    return {r["id"]: r for r in rows}


def freeze(root, output):
    if output.exists():
        raise ValueError("Never overwrite a frozen panel")
    original, dev, heldout = [json.loads(p.read_text()) for p in (SPLITS, DEV, HELDOUT)]
    dataset_sha = digest(root / "train/train.jsonl")
    if (
        original["dataset_sha256"] != dataset_sha
        or dev["dataset_sha256"] != dataset_sha
    ):
        raise ValueError("Dataset differs from original manifests")
    panels = {"dev-A": dev["partitions"]["dev-A"], "train-heldout": heldout["ids"]}
    forbidden = set(original["partitions"]["validation"]) | set(
        dev["partitions"]["dev-B"]
    )
    for name, expected_size in (("dev-A", 152), ("train-heldout", 150)):
        ids = panels[name]
        if (
            len(ids) != expected_size
            or len(set(ids)) != expected_size
            or set(ids) & forbidden
        ):
            raise ValueError("Frozen panel membership is invalid")
    if set(panels["dev-A"]) & set(panels["train-heldout"]) or not set(
        panels["train-heldout"]
    ) <= set(original["partitions"]["train"]):
        raise ValueError("Panel strata overlap or heldout leaves original train")
    runtime_files = sorted((root / "train/zaic_tools").rglob("*.py"))
    if not runtime_files:
        raise ValueError("Official runtime absent")
    result = {
        "schema_version": 1,
        "created_at": timestamp(),
        "panels": panels,
        "dataset_sha256": dataset_sha,
        "catalog_sha256": digest(root / "train/train_tools_catalog.json"),
        "runtime_sha256": {str(p.relative_to(root)): digest(p) for p in runtime_files},
        "manifests_sha256": {str(p): digest(p) for p in (SPLITS, DEV, HELDOUT)},
        "scorer_sha256": {p: digest(p) for p in SCORER_FILES},
        "bootstrap": {"seed": 13001, "repeats": 10000, "unit": "source_id"},
        "heldout_limitation": "Gold agent selection only:136 sources overlap ASR training,13 ASR loss selection; not independent audio evaluation.",
    }
    atomic_json(output, result)
    return result


def panel_rows(root, panel_path, stratum):
    if stratum not in {"dev-A", "train-heldout"}:
        raise ValueError("Only the two approved panel strata may be selected")
    panel = json.loads(panel_path.read_text())
    for path, expected in {
        **panel["manifests_sha256"],
        **panel["scorer_sha256"],
    }.items():
        if digest(path) != expected:
            raise ValueError("Frozen manifest/scorer changed: " + path)
    for path, expected in panel["runtime_sha256"].items():
        if digest(root / path) != expected:
            raise ValueError("Official runtime changed")
    if (
        digest(root / "train/train.jsonl") != panel["dataset_sha256"]
        or digest(root / "train/train_tools_catalog.json") != panel["catalog_sha256"]
    ):
        raise ValueError("Frozen data/catalog changed")
    ids = panel["panels"][stratum]
    expected_ids = (
        json.loads(DEV.read_text())["partitions"]["dev-A"]
        if stratum == "dev-A"
        else json.loads(HELDOUT.read_text())["ids"]
    )
    if ids != expected_ids:
        raise ValueError("Panel IDs differ from their pinned source manifest")
    if len(ids) != len(set(ids)) or len(ids) != (152 if stratum == "dev-A" else 150):
        raise ValueError("Frozen source panel corrupted")
    rows = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    return [rows[i] for i in ids], panel


def source_pair(control, candidate, *, repeats=10000, seed=13001):
    ids = [r["id"] for r in control["details"]]
    unique_index(control["details"], ids, "control")
    unique_index(candidate["details"], ids, "candidate")

    def safe(metrics):
        details = []
        for row in metrics["details"]:
            value = (
                0.0
                if row.get("timed_out") or row.get("execution_error")
                else row["score_with_recorded_timeouts"]
            )
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError("Invalid source score")
            details.append({**row, "score_with_recorded_timeouts": value})
        return {"details": details}

    return paired_bootstrap(safe(control), safe(candidate), repeats=repeats, seed=seed)


def evaluate_artifact(root, rows, path, catalog=None, runtime=None):
    ids = [r["id"] for r in rows]
    predictions, traces = (
        read_jsonl(path),
        read_jsonl(path.with_suffix(".traces.jsonl")),
    )
    by_id = unique_index(predictions, ids, "predictions")
    trace_map = unique_index(traces, ids, "traces")
    predictions, traces = [by_id[i] for i in ids], [trace_map[i] for i in ids]
    run = json.loads(path.with_suffix(".run.json").read_text())
    if run.get("status") != "complete" or run.get("samples") != len(ids):
        raise ValueError("Require a complete run; never inspect partial scores")
    validate_predictions(predictions, traces, ids)
    for pred, trace in zip(predictions, traces, strict=True):
        failed = trace.get("timed_out") or trace.get("execution_error")
        if (
            type(trace.get("timed_out")) is not bool
            or type(trace.get("execution_error")) is not bool
        ):
            raise ValueError("Failure outcomes must be explicit")
        elapsed = trace.get("elapsed_seconds")
        if (
            not isinstance(elapsed, (int, float))
            or not math.isfinite(elapsed)
            or elapsed < 0
        ):
            raise ValueError("Missing or invalid timing")
        if (
            trace.get("pending_tool_call") is not None
            or trace.get("actual_calls_complete") is False
        ):
            raise ValueError("Unresolved actual tool-call evidence")
        executed = [
            event["executed"] for event in trace.get("trace", []) if "executed" in event
        ]
        if not failed and executed != pred["tool_calls"]:
            raise ValueError("Trace execution differs from submitted actual calls")
    catalog = catalog if catalog is not None else tools_from_catalog(root, "train")
    runtime = runtime if runtime is not None else load_runtime(root, "train")
    score = evaluate_train(rows, predictions, catalog, runtime, root, trace_map)
    groups, losses = Counter(), Counter()
    for row, pred, detail in zip(rows, predictions, score["details"], strict=True):
        group, _ = classify(
            pred["tool_calls"], row["label"]["tool_calls"], detail, catalog
        )
        groups[group] += 1
        losses[group] += 100 * (1 - detail["score_with_recorded_timeouts"]) / len(ids)
    summary = {
        "samples": len(ids),
        "score": score["score_with_recorded_timeouts"],
        "full_success": sum(
            d["score_with_recorded_timeouts"] == 1 for d in score["details"]
        ),
        "timeouts": score["timeouts"],
        "execution_errors": score["execution_errors"],
        "empty": sum(not p["tool_calls"] for p in predictions),
        "false_empty": sum(
            d["predicted_calls"] == 0 < d["gold_calls"] for d in score["details"]
        ),
        "p95_seconds": percentile([t["elapsed_seconds"] for t in traces], 0.95),
        "error_groups": dict(groups),
        "lost_points_by_group": dict(losses),
        "artifacts_sha256": {
            str(p): digest(p)
            for p in (
                path,
                path.with_suffix(".traces.jsonl"),
                path.with_suffix(".run.json"),
            )
        },
    }
    return score, summary


def compare(root, panel_path, stratum, control_path, candidate_path, output):
    if output.exists():
        raise ValueError("Never overwrite an evaluation receipt")
    rows, panel = panel_rows(root, panel_path, stratum)
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    control, a = evaluate_artifact(root, rows, control_path, catalog, runtime)
    candidate, b = evaluate_artifact(root, rows, candidate_path, catalog, runtime)
    paired = source_pair(
        control,
        candidate,
        repeats=panel["bootstrap"]["repeats"],
        seed=panel["bootstrap"]["seed"],
    )
    groups = a["lost_points_by_group"].keys() | b["lost_points_by_group"].keys()
    report = {
        "kind": "Official-kit-compatible local proxy; not competition score",
        "created_at": timestamp(),
        "stratum": stratum,
        "panel_sha256": digest(panel_path),
        "control": a,
        "candidate": b,
        "paired": paired,
        "error_group_loss_delta": {
            g: b["lost_points_by_group"].get(g, 0) - a["lost_points_by_group"].get(g, 0)
            for g in sorted(groups)
        },
        "big_bet_metric_gate": paired["delta_points"] >= 5 and paired["ci95"][0] > 0,
        "details": {"control": control["details"], "candidate": candidate["details"]},
        "limitations": [
            panel["heldout_limitation"],
            "D3 labels are descriptive, not unique causal mechanisms.",
            "This CPU report does not authorize a model run, acceptance or BEST promotion.",
        ],
    }
    atomic_json(output, report)
    return report


def reserve_evaluation(ticket_id, output, stratum, paths, purpose):
    """Count each prospective scoring look under the shared v13 bus lock."""
    if output.exists():
        raise ValueError("Evaluation output already exists")
    if not ticket_id.startswith("T-") or not ticket_id[2:].isdigit():
        raise ValueError("Invalid ticket ID")
    bus = Path("outputs/handoff/v13")
    lock = bus / ".lockdir"
    lock.mkdir()
    try:
        path = bus / "tickets" / (ticket_id + ".json")
        ticket = json.loads(path.read_text())
        if (
            ticket["stage"] not in {"approved", "running", "measured"}
            or ticket.get("decided_by") != "ARCH"
        ):
            raise ValueError("Scoring needs an ARCH-approved ticket")
        if ticket_id == "T-003" and purpose != "archive-reproduction":
            raise ValueError("INF2 authorizes archived-score reproduction only")
        evaluations = ticket.setdefault("evaluations", [])
        if any(e["output"] == str(output) for e in evaluations):
            raise ValueError("Evaluation reservation already exists")
        record = {
            "time": timestamp(),
            "output": str(output),
            "stratum": stratum,
            "purpose": purpose,
            "inputs_sha256": {str(p): digest(p) for p in paths},
        }
        evaluations.append(record)
        if stratum == "dev-A":
            ticket["dev_a_looks"] = ticket.get("dev_a_looks", 0) + 1
        atomic_json(path, ticket)
        return record
    finally:
        lock.rmdir()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("freeze", "compare"))
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--panel", type=Path)
    p.add_argument("--stratum", choices=("dev-A", "train-heldout"))
    p.add_argument("--control", type=Path)
    p.add_argument("--candidate", type=Path)
    p.add_argument("--ticket")
    p.add_argument("--purpose", choices=("archive-reproduction", "new-decision"))
    args = p.parse_args()
    if args.action == "freeze":
        result = freeze(args.root, args.output)
        print(json.dumps({k: len(v) for k, v in result["panels"].items()}))
    else:
        if not all(
            (
                args.panel,
                args.stratum,
                args.control,
                args.candidate,
                args.ticket,
                args.purpose,
            )
        ):
            p.error(
                "compare requires panel, stratum, control, candidate, ticket and purpose"
            )
        reserve_evaluation(
            args.ticket,
            args.output,
            args.stratum,
            [args.panel, args.control, args.candidate],
            args.purpose,
        )
        result = compare(
            args.root,
            args.panel,
            args.stratum,
            args.control,
            args.candidate,
            args.output,
        )
        print(
            json.dumps(
                {
                    "stratum": result["stratum"],
                    "control": result["control"]["score"],
                    "candidate": result["candidate"]["score"],
                    "paired": result["paired"],
                }
            )
        )

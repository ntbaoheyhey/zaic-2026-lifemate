"""Score R trajectories on the Mac; select only complete, evidenced task groups."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from v20_score_g0 import collect_panel, rollout_metric
from v22_training import sha
from v25_r_rollouts import inference_rows, validate_plan
from v25_sampling import rollout_seed, sampling_options

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def classify(scores):
    if len(scores) != 4 or any(s is None for s in scores):
        return "unobserved"
    if any(type(s) not in (int, float) or not 0 <= s <= 1 for s in scores):
        raise ValueError("R rewards must be finite scores between zero and one")
    if scores[0] == 1:
        return "greedy_solved"
    return "fixable" if 1 in scores[1:] else "all_fail"


def error_type(detail, calls, gold):
    if detail["score_with_recorded_timeouts"] == 1:
        return "pass"
    if detail["execution_error"]:
        return "execution_error"
    if detail["timed_out"]:
        return "timeout"
    if not detail["hash_valid"]:
        return "hash_invalid"
    if detail["schema_rejections"]:
        return "schema_rejection"
    if not calls and gold:
        return "empty"
    predicted = Counter(c["name"] for c in calls)
    expected = Counter(c["name"] for c in gold)
    if predicted - expected:
        return "extra_or_wrong_tool"
    if expected - predicted:
        return "missing_call"
    return "wrong_arguments_or_state"


def trajectory_length(trace, calls):
    # A batched response can appear on multiple events; count each turn once.
    turns = {}
    for event in trace.get("trace", []):
        if "model_output" in event:
            turns[event["step"]] = event["model_output"]
    return sum(len(text.encode()) for text in turns.values()) or len(
        json.dumps(calls, ensure_ascii=False, separators=(",", ":")).encode()
    )


def summarize(tasks, outcomes):
    summary = {
        "expected_tasks": len(tasks),
        "complete_tasks": 0,
        "greedy_solved": 0,
        "fixable": 0,
        "all_fail": 0,
        "unobserved": 0,
        "greedy_measured": 0,
        "greedy_score": None,
        "fixable_share": None,
        "all_fail_share": None,
    }
    greedy = []
    fixable_sources = set()
    for task in tasks:
        group = outcomes.get(task["id"], {})
        scores = [group.get(str(i), {}).get("reward") for i in range(4)]
        status = classify(scores)
        summary[status] += 1
        summary["complete_tasks"] += status != "unobserved"
        if scores[0] is not None:
            greedy.append(scores[0])
        if status == "fixable":
            fixable_sources.add(task["source_id"])
    summary["greedy_measured"] = len(greedy)
    summary["greedy_score"] = 100 * sum(greedy) / len(greedy) if greedy else None
    summary["fixable_sources"] = len(fixable_sources)
    if summary["complete_tasks"]:
        for status in ("fixable", "all_fail"):
            summary[status + "_share"] = summary[status] / summary["complete_tasks"]
    return summary


def select_task(task, group):
    """Select a fully measured task using the preregistered RFT weights."""
    status = classify([group.get(str(i), {}).get("reward") for i in range(4)])
    result = {"id": task["id"], "source_id": task["source_id"], "status": status}
    if status == "fixable":
        winner = min(
            (i for i in range(1, 4) if group[str(i)]["reward"] == 1),
            key=lambda i: (
                group[str(i)]["trajectory_bytes"],
                group[str(i)]["calls"],
                i,
            ),
        )
        result.update(rollout_index=winner, repeats=3)
    elif status == "all_fail":
        result.update(gold=True, repeats=2)
    return result


def score(tasks, launches, collected, output):
    if output.exists() or len(launches) != len(collected) or not launches:
        raise ValueError("Require paired sealed plans/results and a fresh report")
    receipt = json.loads((tasks / "receipt.json").read_text())
    if (
        sha(tasks / "bundle/manifest.json") != receipt["manifest_sha256"]
        or sha(tasks / "scoring.local.jsonl") != receipt["scoring_sha256"]
    ):
        raise ValueError("Local R task or label pin changed")
    _, manifest = inference_rows(tasks / "bundle", 0)
    ids = manifest["ids"]
    labels = {r["id"]: r for r in read_jsonl(tasks / "scoring.local.jsonl")}
    if set(labels) != set(ids):
        raise ValueError("R local labels and manifest differ")
    paths = defaultdict(list)
    used = set()
    pins = {}
    for launch, directory in zip(launches, collected, strict=True):
        plan = json.loads((launch / "plan.local.json").read_text())
        preflight = json.loads((launch / "cpu-preflight.json").read_text())
        validate_plan(plan)
        if (
            sha(launch / "plan.local.json") != preflight["plan_sha256"]
            or plan["task_manifest_sha256"] != receipt["manifest_sha256"]
            or preflight["local_scoring_sha256"] != receipt["scoring_sha256"]
            or plan["job_index"] in used
        ):
            raise ValueError("R plan identity, labels or disjoint shard pins differ")
        used.add(plan["job_index"])
        provenance = json.loads((directory / "input-provenance.json").read_text())
        for key, value in {
            "job": plan["job"],
            "file_pins": plan["pins"],
            "spec": plan["spec"],
            "task_manifest_sha256": receipt["manifest_sha256"],
            "training": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "single_gpu_per_process": True,
        }.items():
            if provenance.get(key) != value:
                raise ValueError("Remote R provenance differs: " + key)
        pins[plan["job"]] = {
            "plan": preflight["plan_sha256"],
            "provenance": sha(directory / "input-provenance.json"),
        }
        for shard in (2 * plan["job_index"], 2 * plan["job_index"] + 1):
            expected_rows, _ = inference_rows(tasks / "bundle", shard)
            expected_ids = [row["id"] for row in expected_rows]
            for index in range(4):
                path = directory / f"r-p{shard}/rollout-{index}.jsonl"
                # Validate shard ownership before combining partial evidence.
                collect_panel([path], expected_ids)
                paths[index].append(path)
    root = tasks / "bundle/data"
    runtime, catalog = load_runtime(root, "train"), tools_from_catalog(root, "train")
    outcomes = defaultdict(dict)
    artifacts = {}
    for index in range(4):
        panel = collect_panel(paths[index], ids)
        artifacts.update(panel["artifacts_sha256"])
        observed = sorted(set(panel["predictions"]) & set(panel["traces"]))
        if not observed:
            continue
        for sid in observed:
            trace = panel["traces"][sid]
            expected = {
                "index": index,
                "seed": rollout_seed(sid, index),
                **sampling_options(index),
            }
            if trace.get("sampling_requested") != expected:
                raise ValueError("Requested R sampling provenance differs")
            if (
                not trace.get("timed_out")
                and not trace.get("execution_error")
                and trace.get("sampling") != expected
            ):
                raise ValueError("Completed R sampling provenance differs")
        subset = {**panel, "complete": True, "expected": len(observed)}
        subset["predictions"] = {sid: panel["predictions"][sid] for sid in observed}
        subset["traces"] = {sid: panel["traces"][sid] for sid in observed}
        measured = rollout_metric(subset, observed, root, labels, catalog, runtime)
        for detail in measured["details"]:
            sid = detail["id"]
            calls = panel["predictions"][sid]["tool_calls"]
            outcomes[sid][str(index)] = {
                "reward": detail["score_with_recorded_timeouts"],
                "calls": len(calls),
                "trajectory_bytes": trajectory_length(panel["traces"][sid], calls),
                "seed": rollout_seed(sid, index),
                "error_type": error_type(
                    detail, calls, labels[sid]["label"]["tool_calls"]
                ),
                "details": detail,
            }
    summary = summarize(manifest["tasks"], outcomes)
    groups = defaultdict(list)
    selections = []
    for task in manifest["tasks"]:
        sid = task["id"]
        group = outcomes[sid]
        apps = sorted(
            {c["name"].split(".")[0] for c in labels[sid]["label"]["tool_calls"]}
        )
        app = task.get("app", "+".join(apps) or "no_call")
        groups["view:" + task["view"]].append(task)
        groups["app:" + app].append(task)
        selections.append(select_task(task, group))
    errors = Counter(
        group["0"]["error_type"] for group in outcomes.values() if "0" in group
    )
    result = {
        "pool": receipt["kind"],
        "summary": summary,
        "groups": {
            name: summarize(values, outcomes) for name, values in groups.items()
        },
        "greedy_error_types": dict(errors),
        "task_manifest_sha256": receipt["manifest_sha256"],
        "local_scoring_sha256": receipt["scoring_sha256"],
        "jobs": pins,
        "artifacts_sha256": artifacts,
        "score_on": "Mac CPU",
        "gate_scope": "Combine disjoint train and synth pools before deciding the300-task gate",
    }
    output.mkdir(parents=True)
    atomic_json(output / "report.json", result)
    atomic_json(output / "outcomes.json", outcomes)
    atomic_json(output / "selections.json", selections)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument(
        "--launch", dest="launches", type=Path, action="append", required=True
    )
    parser.add_argument("--collected", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    result = score(**vars(parser.parse_args()))
    print(json.dumps({"pool": result["pool"], **result["summary"]}))


if __name__ == "__main__":
    main()

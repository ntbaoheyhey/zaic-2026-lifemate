"""CPU-only R3 expansion protocol; no upload, model loading, or implicit launch.

Gold tool names are an explicit training-only hint. Gold arguments and final
states stay local. A complete verified pilot is required before emitting tasks.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from prepare_cuda_latency import sanitize
from r11_audit_rationalization import read_rollouts
from r11_rationalize import digest, summarize

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp


def trial_seed(source_id, trial):
    return int(hashlib.sha256(f"R11:{source_id}:{trial}".encode()).hexdigest()[:8], 16)


def require_pilot_gate(plan_path, directory):
    """Recompute the frozen 64-source gate, rather than trusting its boolean."""
    plan_path, directory = Path(plan_path), Path(directory)
    plan = json.loads(plan_path.read_text())
    report_path = directory / "report.json"
    report = json.loads(report_path.read_text())
    if len(plan["ids"]) != 64 or len(set(plan["ids"])) != 64:
        raise ValueError("Expansion needs the complete frozen64 pilot")
    if report.get("input_sha256", {}).get(str(plan_path)) != digest(plan_path):
        raise ValueError("Pilot plan binding changed")
    for path, sha in report["input_sha256"].items():
        if Path(path).is_absolute() or digest(path) != sha:
            raise ValueError("Pilot input fingerprint changed")
    for name in ("rollouts.jsonl", "stripped-trajectories.jsonl"):
        path = directory / name
        if report["files_sha256"].get(str(path)) != digest(path):
            raise ValueError("Pilot output fingerprint changed")
    records = read_rollouts(directory / "rollouts.jsonl")
    measured = summarize(records, plan["ids"])
    if any(report.get(k) != v for k, v in measured.items()):
        raise ValueError("Pilot report disagrees with complete rollout records")
    if any(r["seed"] != trial_seed(r["id"], r["trial"]) for r in records):
        raise ValueError("Pilot rollout seed changed")
    if not measured["expand_gate_met"]:
        raise ValueError("R3 expansion gate failed; no tasks may be emitted")
    return {
        "pilot_report": str(report_path),
        "pilot_report_sha256": digest(report_path),
        "plan_sha256": digest(plan_path),
        "measured": measured,
    }


def training_ids(original, prepared, heldout):
    available = set(prepared["partitions"]["train"])
    excluded = set(prepared["partitions"]["train-heldout"]) | set(heldout["ids"])
    allowed = available - set(heldout["ids"])
    if (
        not allowed
        or allowed & excluded
        or not allowed <= set(original["partitions"]["train"])
    ):
        raise ValueError("Expansion sources cross the frozen train boundary")
    return sorted(
        allowed,
        key=lambda sid: hashlib.sha256(f"R11-expand:{sid}".encode()).digest(),
    )


def task_records(rows, ids, catalog):
    """Build exactly four name-hinted tasks per training source, with no gold args."""
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Require unique nonempty training source IDs")
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows) or not set(ids) <= by_id.keys():
        raise ValueError("Training input IDs are missing or duplicated")
    tasks = []
    for sid in ids:
        row = by_id[sid]
        names = {c["name"] for c in row["label"]["tool_calls"]} | {
            "sys.ask_missing_info"
        }
        if not names <= catalog.keys():
            raise ValueError("Training hint contains an unknown tool")
        for trial in range(1, 5):
            tasks.append(
                {
                    "id": f"{sid}:r3:{trial}",
                    "source_id": sid,
                    "trial": trial,
                    "seed": trial_seed(sid, trial),
                    "tool_names": sorted(names),
                    "sample": sanitize(row),
                }
            )
    return tasks


class TaskToolHint:
    """Consume only a task's explicit training-only names, never a gold row."""

    def __init__(self, task, catalog):
        if set(task) != {"id", "source_id", "trial", "seed", "tool_names", "sample"}:
            raise ValueError("Unexpected expansion task fields")
        sid, trial = task["source_id"], task["trial"]
        if (
            type(trial) is not int
            or trial not in range(1, 5)
            or task["id"] != f"{sid}:r3:{trial}"
            or task["seed"] != trial_seed(sid, trial)
            or task["sample"]["id"] != sid
            or sanitize(task["sample"]) != task["sample"]
        ):
            raise ValueError("Task identity or sanitized input differs")
        names = task["tool_names"]
        if (
            not isinstance(names, list)
            or any(not isinstance(n, str) for n in names)
            or names != sorted(set(names))
            or "sys.ask_missing_info" not in names
            or not set(names) <= catalog.keys()
        ):
            raise ValueError("Task hint must contain unique known training tool names")
        self.sid, self.names = sid, frozenset(names)

    def predict_names(self, item, initial_environment, method, source_id):
        if source_id != self.sid or method != "oracle-training-only":
            raise ValueError("Explicit training hint used outside its source/mode")
        return self.names


def prepare_task_plan(root, pilot_plan, pilot_output, output, catalog):
    """Emit a local plan only after the gate; staging and Kaggle checks are separate."""
    root, output = Path(root), Path(output)
    if output.is_absolute() or output.exists():
        raise ValueError("Use a fresh relative expansion output")
    receipt = require_pilot_gate(pilot_plan, pilot_output)
    paths = [
        Path(p)
        for p in (
            "outputs/splits.json",
            "outputs/p4-training-partition-01/manifest.json",
            "outputs/v8-r-agent-heldout-150-01/manifest.json",
        )
    ]
    plan = json.loads(Path(pilot_plan).read_text())
    if digest(root / "train/train.jsonl") != plan["dataset_sha256"] or any(
        digest(p) != plan["input_sha256"].get(str(p)) for p in paths
    ):
        raise ValueError("Frozen train partition or dataset changed")
    ids = training_ids(*(json.loads(p.read_text()) for p in paths))
    if len(ids) != plan["fit_pool"]:
        raise ValueError("Training pool differs from pilot provenance")
    tasks = task_records(read_jsonl(root / "train/train.jsonl"), ids, catalog)
    output.mkdir(parents=True)
    path = output / "tasks.jsonl"
    with path.open("x") as handle:
        for task in tasks:
            handle.write(json.dumps(task, ensure_ascii=False) + "\n")
    manifest = {
        "time": timestamp(),
        "status": "local-task-plan-only",
        "gate_receipt": receipt,
        "sources": len(ids),
        "tasks": len(tasks),
        "ids": ids,
        "sampling": {"temperature": 0.7, "top_p": 0.9, "top_k": 0},
        "input_sha256": {str(p): digest(p) for p in [*paths, Path(pilot_plan)]},
        "files_sha256": {str(path): digest(path)},
        "constraints": (
            "TRAIN-only oracle tool names; no gold args/final states. "
            "Kaggle FP16 outputs must be scored/replayed locally. "
            "Never combine Mac greedy and Kaggle hints as a paired quality result. "
            "Private source-access/quota/claim/CPU2/preflight4 still required. "
            "This plan does not authorize model training or submission."
        ),
    }
    atomic_json(output / "manifest.json", manifest)
    return manifest

"""Prepare a v22 continuation from collected receipts, leaving tensors on Kaggle."""

from __future__ import annotations

import argparse
import base64
import copy
import json
from pathlib import Path

from v22_jobs import seal
from v22_training import fingerprint, probe_stop, sha


def continuation(parent_plan, collected, job):
    plan = copy.deepcopy(parent_plan)
    collected = Path(collected)
    fit = collected / "fit"
    latest = json.loads((fit / "latest.json").read_text())
    checkpoint = (fit / "checkpoints" / latest["checkpoint"]).resolve()
    if not checkpoint.is_relative_to(fit.resolve()):
        raise ValueError("Checkpoint must belong to the collected parent")
    receipt_path = checkpoint / "resume-receipt.json"
    receipt = json.loads(receipt_path.read_text())
    record = json.loads((checkpoint / "training.json").read_text())
    config = plan["config"]
    expected = fingerprint(config["arm"], config["pool_pins"])
    position = {k: latest[k] for k in ("epoch", "cursor", "sources_seen")}
    if (
        receipt["fingerprint"] != expected
        or record["state"]["fingerprint"] != expected
        or receipt["next_position"] != position
        or any(record["state"][key] != value for key, value in position.items())
        or sha(checkpoint / "training.json")
        != receipt["files_sha256"]["training.json"]
    ):
        raise ValueError("Parent recipe, data or exact cursor changed")
    history = list(config.get("prior_probes", []))
    history.extend(
        json.loads(path.read_text())
        for path in sorted((fit / "evaluation").glob("*/H20.summary.json"))
    )
    history.sort(key=lambda row: row["sources_seen"])
    if record["state"].get("nonfinite_loss") or probe_stop(history):
        raise ValueError("Parent reached a v22 loss or probe stop")
    epochs = config["arm"]["epochs"]
    if epochs is not None and position["epoch"] >= epochs:
        raise ValueError("Arm has completed its planned epochs")
    wall = json.loads((collected / "wall-result.json").read_text())
    charged = config.get("charged_seconds", 0) + wall["elapsed_seconds"]
    remaining = config["arm"]["time_cap_hours"] * 3600 - charged
    if remaining <= 0:
        raise ValueError("Arm has reached its time cap")
    parent_job = plan["job"]
    config.update(job=job, prior_probes=history, charged_seconds=charged)
    plan.update(
        job=job,
        smoke=False,
        hard_wall_seconds=min(39600, int(remaining)),
        resume={
            "parent_job": parent_job,
            "receipt_sha256": sha(receipt_path),
            "next_position": position,
        },
    )
    return plan


def prepare(parent_plan, collected, output):
    output = Path(output)
    plan = continuation(
        json.loads(Path(parent_plan).read_text()), collected, output.name
    )
    worker = base64.b64decode(plan["files"]["scripts/v22_worker.py"])
    report = seal(plan, worker, output)
    report.update(
        passed=True,
        parent_job=plan["resume"]["parent_job"],
        resume=plan["resume"],
        charged_seconds=plan["config"]["charged_seconds"],
        pool_pins=plan["config"]["pool_pins"],
        weights_downloaded=False,
    )
    (output / "cpu-preflight.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent-plan", "collected", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.parent_plan, args.collected, args.output)))


if __name__ == "__main__":
    main()

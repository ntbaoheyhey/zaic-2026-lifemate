"""Prepare a v22 continuation from collected receipts, leaving tensors on Kaggle."""

from __future__ import annotations

import argparse
import base64
import copy
import json
import math
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_jobs import digest, seal
from v22_prepare import selected_asr
from v22_training import fingerprint, probe_stop, sha


def continuation(parent_plan, collected, job, *, segment_seconds=39600):
    if type(segment_seconds) is not int or not 0 < segment_seconds <= 14 * 3600:
        raise ValueError("Require a positive bounded segment cap")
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
        or sha(checkpoint / "training.json") != receipt["files_sha256"]["training.json"]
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
    if budget := plan.get("pilot_continuation"):
        cap = budget["segment_seconds"]
        elapsed = wall["elapsed_seconds"]
        pilot_elapsed = budget["pilot_elapsed_seconds"]
        continued_elapsed = budget.get("continuation_elapsed_seconds", 0)
        if (
            type(cap) is not int
            or not 0 < cap <= 39600
            or any(
                not math.isfinite(value) or value < 0
                for value in (elapsed, pilot_elapsed, continued_elapsed)
            )
        ):
            raise ValueError("Invalid pilot continuation budget")
        continued_elapsed += elapsed
        remaining = min(remaining, cap - pilot_elapsed - continued_elapsed)
        if remaining < 1:
            raise ValueError("Pilot continuation has reached its segment time cap")
        budget["continuation_elapsed_seconds"] = continued_elapsed
    parent_job = plan["job"]
    config.update(job=job, prior_probes=history, charged_seconds=charged)
    plan.update(
        job=job,
        smoke=False,
        hard_wall_seconds=min(segment_seconds, int(remaining)),
        resume={
            "parent_job": parent_job,
            "receipt_sha256": sha(receipt_path),
            "next_position": position,
        },
    )
    return plan


def refresh_evaluation_asr(plan, record, metadata, shared_inputs=None):
    """Replace evaluation ASR metadata while keeping exact training state fixed."""
    shared = bool(plan.get("external_assets"))
    if shared and shared_inputs is None:
        raise ValueError("Provide the pinned shared inputs to replace evaluation ASR")
    expanded = expand_assets(copy.deepcopy(plan), shared_inputs)
    payloads = {
        name: base64.b64decode(value, validate=True)
        for name, value in expanded["files"].items()
    }
    files, spec, asr = selected_asr(
        payloads, expanded["config"]["evaluation_spec"], record, metadata
    )
    expanded["config"].update(evaluation_spec=spec, **asr)
    expanded["files"] = {
        name: base64.b64encode(value).decode() for name, value in files.items()
    }
    expanded["pins"] = {name: digest(value) for name, value in files.items()}
    return externalize(expanded, shared_inputs) if shared else expanded


def prepare(
    parent_plan,
    collected,
    output,
    *,
    asr_record=None,
    asr_metadata=None,
    shared_inputs=None,
    noisy_datasets=None,
    repo=None,
):
    if (asr_record is None) != (asr_metadata is None):
        raise ValueError("Provide both the selected ASR record and its metadata")
    output = Path(output)
    plan = continuation(
        json.loads(Path(parent_plan).read_text()), collected, output.name
    )
    if asr_record is not None:
        plan = refresh_evaluation_asr(plan, asr_record, asr_metadata, shared_inputs)
    if noisy_datasets is not None:
        from v22_noisy_switch import refresh_noisy_pools, replacements_from_manifest

        if repo is None:
            raise ValueError("Provide the repository for pinned noisy datasets")
        datasets = json.loads(Path(noisy_datasets).read_text())
        plan = refresh_noisy_pools(
            plan,
            replacements_from_manifest(repo, datasets, plan["config"]["arm"]),
            shared_inputs,
            provenance=datasets["asr"],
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
        noisy_pool_transition=plan["config"].get("noisy_pool_transition"),
    )
    (output / "cpu-preflight.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent-plan", "collected", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--asr-record", type=Path)
    parser.add_argument("--asr-metadata", type=Path)
    parser.add_argument("--shared-inputs", type=Path)
    parser.add_argument("--noisy-datasets", type=Path)
    parser.add_argument("--repo", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.parent_plan,
                args.collected,
                args.output,
                asr_record=args.asr_record,
                asr_metadata=args.asr_metadata,
                shared_inputs=args.shared_inputs,
                noisy_datasets=args.noisy_datasets,
                repo=args.repo,
            )
        )
    )


if __name__ == "__main__":
    main()

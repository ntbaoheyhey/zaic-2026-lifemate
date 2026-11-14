"""Seal the next D training segment from exact state and local gate evidence."""

from __future__ import annotations

import argparse
import base64
import copy
import json
import math
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_jobs import seal
from v22_training import fingerprint, resumed_state, sha
from v25_train_worker import nonfinite_alarm, validate_plan

from lifemate.run_io import atomic_json


def continuation(plan, state, receipt, measurement, elapsed):
    result = copy.deepcopy(plan)
    config = result["config"]
    arm = config["arm_name"]
    if (
        arm not in {"K1", "KB", "R1"}
        or measurement["job"] != plan["job"]
        or measurement["sources_seen"] != state["sources_seen"]
        or state.get("nonfinite_loss")
        or state["fingerprint"] != fingerprint(config["arm"], config["pool_pins"])
        or receipt["fingerprint"] != state["fingerprint"]
        or set(receipt["next_position"]) != {"epoch", "cursor", "sources_seen"}
        or any(state[k] != v for k, v in receipt["next_position"].items())
        or not {"optimizer.pt", "adapter/adapter_model.safetensors"}
        <= receipt["files_sha256"].keys()
    ):
        raise ValueError("Require the exact finite card checkpoint and local score")
    verdict = measurement["verdict"]
    if arm in {"K1", "R1"}:
        if verdict.get("status") != "COMPLETE" or verdict.get("value") != "pass":
            raise ValueError(
                f"{arm} continuation requires its passing first checkpoint"
            )
    elif verdict.get("status") != "NO_COLLAPSE_ALARM":
        raise ValueError("KB segment one must have no collapse alarm")
    if not math.isfinite(elapsed) or not 0 < elapsed <= plan["hard_wall_seconds"]:
        raise ValueError("Require bounded measured wall time")
    spent = config.get("charged_seconds", 0) + math.ceil(elapsed)
    total = plan.get("total_arm_wall_seconds", config["arm"]["time_cap_hours"] * 3600)
    cap = {"KB": 41400, "K1": 28800, "R1": 21600}[arm]
    if total > (75600 if arm == "KB" else cap):
        raise ValueError("Total arm wall budget exceeds its authorized cap")
    remaining = min(cap, int(total - spent))
    sources = config["arm"]["source_budget"] - state["sources_seen"]
    if sources <= 0 or remaining <= 4500:
        raise ValueError("No runnable source or wall budget remains")
    config["charged_seconds"] = spent
    # The arm, pool pins, source cursor, RNG, optimizer and cosine offsets stay
    # exactly as launched. No new wave transition or warm-up is introduced.
    resumed_state(config, state)
    result.update(
        hard_wall_seconds=remaining,
        evaluation_reserve_seconds=min(
            plan.get("evaluation_reserve_seconds", 6000), remaining - 901
        ),
        segment_sources=sources,
        segment_kind="final",
        total_arm_wall_seconds=total,
        resume={"parent_job": plan["job"], "next_position": receipt["next_position"]},
    )
    return result


def prepare(reference, shared_inputs, collected, measurement, output):
    if output.exists():
        raise ValueError("Preserve any existing continuation plan")
    parent = json.loads((reference / "plan.local.json").read_text())
    pre = json.loads((reference / "cpu-preflight.json").read_text())
    if sha(reference / "plan.local.json") != pre["plan_sha256"]:
        raise ValueError("Parent plan changed")
    collection = json.loads((collected / "collection.json").read_text())
    if collection["job"] != parent["job"] or collection["remote_status"] not in {
        "COMPLETE",
        "ERROR",
    }:
        raise ValueError("Collect the terminal parent first")

    def checked(name):
        path = (collected / name).resolve()
        if not path.is_relative_to(collected.resolve()) or sha(path) != collection[
            "files_sha256"
        ].get(name):
            raise ValueError("Collected continuation evidence changed")
        return json.loads(path.read_text())

    latest = checked("fit/training-finished.json")
    if latest != checked("fit/latest.json"):
        raise ValueError("Training did not finish at its latest exact checkpoint")
    checkpoint = latest["checkpoint"]
    if Path(checkpoint).name != checkpoint:
        raise ValueError("Invalid checkpoint name")
    prefix = "fit/checkpoints/" + checkpoint + "/"
    record = checked(prefix + "training.json")
    receipt = checked(prefix + "resume-receipt.json")
    for name in ("training.json", "input-provenance.json"):
        checked(prefix + name)
        if sha(collected / prefix / name) != receipt["files_sha256"][name]:
            raise ValueError("Exact-state receipt differs from checkpoint metadata")
    checked("fit/input-provenance.json")
    if (collected / prefix / "input-provenance.json").read_bytes() != (
        collected / "fit/input-provenance.json"
    ).read_bytes():
        raise ValueError("Checkpoint belongs to another segment")
    wall = checked("wall-result.json")
    score = json.loads(measurement.read_text())
    if (
        score["plan_sha256"] != pre["plan_sha256"]
        or score["checkpoint"] != checkpoint
        or nonfinite_alarm(collected / "fit")
    ):
        raise ValueError("Require a measured finite final checkpoint")
    plan = continuation(
        parent, record["state"], receipt, score, wall["elapsed_seconds"]
    )
    receipt_pin = sha(collected / prefix / "resume-receipt.json")
    plan["resume"]["receipt_sha256"] = receipt_pin
    plan["job"] = output.parent.name
    plan["config"]["job"] = plan["job"]
    plan["files"] = expand_assets(parent, shared_inputs)["files"]
    validate_plan(plan)
    worker = base64.b64decode(
        plan["files"]["scripts/v25_train_worker.py"], validate=True
    )
    plan = externalize(plan, output.parent / "shared-assets")
    report = seal(plan, worker, output)
    for name, pin in pre["local_scoring_sha256"].items():
        path = reference / "scoring-local" / name
        if Path(name).is_absolute() or ".." in Path(name).parts or sha(path) != pin:
            raise ValueError("Local scoring labels changed")
        dest = output / "scoring-local" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(path.read_bytes())
    report.update(
        passed=True,
        required_private_datasets=[],
        required_private_kernels=[
            {
                "job": parent["job"],
                "kernel_slug": collection["kernel_slug"],
                "notebook_version": collection["notebook_version"],
                "receipt_path": prefix + "resume-receipt.json",
                "receipt_sha256": receipt_pin,
            }
        ],
        parent_measurement_sha256=sha(measurement),
        parent_measurement=str(measurement),
        parent_collection_sha256=sha(collected / "collection.json"),
        local_scoring_sha256=pre["local_scoring_sha256"],
        card_pool_report_sha256=pre["card_pool_report_sha256"],
        total_arm_wall_seconds=plan["total_arm_wall_seconds"],
        charged_seconds=plan["config"]["charged_seconds"],
        inference_delta="tool_cards only",
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        weights_downloaded=False,
    )
    atomic_json(output / "cpu-preflight.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "shared-inputs", "collected", "measurement", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()

"""Validate the explicitly authorized finite G1e time-cap recovery."""

from __future__ import annotations

import math
import re
from pathlib import Path

from v26a_training_plan import load, sha


def finite(value):
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(finite(v) for v in value.values())
    if isinstance(value, list):
        return all(finite(v) for v in value)
    return True


def timecap_evidence(parent, collected):
    """Rehash raw evidence; never relabel an ERROR as a successful checkpoint."""
    collected = Path(collected)
    receipt = load(collected / "collection.json")
    config = parent["config"]
    if (
        parent["job"] != "v26a-g1e-final-01"
        or parent["mode"] != "continuation"
        or config["arm_name"] != "G1e"
        or config["arm"]["time_cap_hours"] != 14
        or receipt["job"] != parent["job"]
        or receipt["remote_status"] != "ERROR"
        or receipt["weights_downloaded"] is not False
    ):
        raise ValueError("Only the diagnosed G1e time-cap ERROR may recover")
    for name, pin in receipt["files_sha256"].items():
        path = (collected / name).resolve()
        if not path.is_relative_to(collected.resolve()) or sha(path) != pin:
            raise ValueError("Time-cap evidence changed or escaped its root")
    wall = load(collected / "wall-result.json")
    finished = load(collected / "fit/training-finished.json")
    latest = load(collected / "fit/latest.json")
    prefix = "fit/checkpoints/c00002472/"
    required_raw = {"wall-result.json", "fit/training-finished.json", "fit/latest.json",
                    prefix + "training.json", prefix + "resume-receipt.json",
                    prefix + "input-provenance.json"}
    if not required_raw <= receipt["files_sha256"].keys():
        raise ValueError("Time-cap collection omits required resume evidence")
    record = load(collected / (prefix + "training.json"))
    resume = load(collected / (prefix + "resume-receipt.json"))
    state = finished["state"]
    expected = {"epoch": 0, "cursor": 2472, "sources_seen": 2472}
    if (
        wall["exit_code"] != 1
        or not finite([wall, finished, record, resume])
        or wall["elapsed_seconds"] <= 0
        or finished["stop"] != "segment-time-cap"
        or any(state.get(k) != v for k, v in expected.items())
        or any(latest.get(k) != v for k, v in expected.items())
        or latest["checkpoint"] != "c00002472"
        or state.get("nonfinite_loss") is not False
        or state.get("nonfinite_gradient") is not False
        or state.get("updates") != 618
        or state.get("attempted_updates") != 618
        or state.get("skips") != 0
        or resume["next_position"] != expected
        or resume["fingerprint"] != state["fingerprint"]
        or {k: v for k, v in state.items() if k != "training_seconds"}
        != {k: v for k, v in record["state"].items() if k != "training_seconds"}
    ):
        raise ValueError("Require the finite c2472 optimizer boundary and time-cap stop")
    pins = resume["files_sha256"]
    required = {"training.json", "optimizer.pt", "input-provenance.json",
                "adapter/adapter_config.json", "adapter/adapter_model.safetensors"}
    if not required <= pins.keys() or any(
        not re.fullmatch(r"[0-9a-f]{64}", pin) for pin in pins.values()
    ):
        raise ValueError("Require pinned adapter, optimizer and resume provenance")
    for name in ("training.json", "input-provenance.json"):
        if sha(collected / (prefix + name)) != pins[name]:
            raise ValueError("Resume metadata changed")
    charged = config.get("charged_seconds", 0) + wall["elapsed_seconds"]
    remaining = 14 * 3600 - charged
    if not math.isfinite(charged) or not 300 < remaining <= 4114:
        raise ValueError("Keep the original cumulative G1e budget")
    return {
        "kind": "finite_segment_time_cap",
        "authorization": "USER-APPROVED v27.6 R0 G1e recovery",
        "parent_job": parent["job"],
        "collection_sha256": sha(collected / "collection.json"),
        "finished_sha256": sha(collected / "fit/training-finished.json"),
        "resume_receipt_sha256": sha(collected / (prefix + "resume-receipt.json")),
        "sources_seen": 2472, "sources_remaining": 128,
        "charged_seconds": charged, "remaining_seconds": remaining,
        "original_arm_cap_hours": 14,
    }


def checked_recovery(repo, plan, prior):
    """Allow one failed dependency only after its separate immutable-plan GO."""
    repo = Path(repo)
    marker = plan.get("v27_timecap_recovery")
    if not marker:
        return False
    parent_root = repo / "outputs/kaggle" / marker["parent_job"]
    parent = load(parent_root / "launch/plan.local.json")
    if marker != timecap_evidence(parent, parent_root / "collected"):
        raise ValueError("Recovery differs from the raw finite time-cap checkpoint")
    review_path = repo / "outputs/handoff/v22/C/v27C-g1e-recovery-plan.json"
    review = load(review_path)
    plan_path = repo / "outputs/kaggle" / plan["job"] / "launch/plan.local.json"
    if (
        plan["job"] != "v26a-g1e-final-02"
        or prior["job"] != marker["parent_job"]
        or prior["status"] != "failed"
        or prior["last_remote_status"] != "ERROR"
        or prior["session"] not in {"V26A", "V27"}
        or review.get("verdict") != "GO"
        or load(plan_path) != plan
        or review.get("plan_sha256") != sha(plan_path)
        or review.get("parent_collection_sha256") != marker["collection_sha256"]
    ):
        raise ValueError("Finite ERROR recovery needs an exact separate checker GO")
    return True

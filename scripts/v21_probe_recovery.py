"""Recover unstarted H20 samples without replaying training or attempted IDs."""

import json
import math
import sys
from pathlib import Path

from submission_runtime import HardWatchdog


class ReapingProbeWatchdog(HardWatchdog):
    """Keep the same SIGKILL deadline; reap its process before another sample."""

    def close(self, *, final=False):
        # No inference grace: the parent close dispatches SIGKILL immediately.
        # Waiting for OS teardown cannot start another sample or reuse its GPU.
        return super().close(final=True)


def pending_ids(contract, ids):
    completed = contract["completed_ids"]
    interrupted = contract["interrupted_ids"]
    attempted = completed + interrupted
    unstarted = contract.get("all_panels_unstarted") is True
    if (
        len(ids) != 20
        or len(set(ids)) != 20
        or len(set(attempted)) != len(attempted)
        or ids[: len(attempted)] != attempted
        or (not interrupted and not unstarted)
        or (unstarted and (attempted or contract.get("attempts_sha256") != {}))
        or len(attempted) >= 20
        or contract.get("training") is not False
    ):
        raise ValueError("Recovery requires a preserved, nonreplayed H20 prefix")
    return ids[len(attempted) :]


def run(stage, work, plan, deadline, env):
    from v208_fit import bounded
    from v208_g1_eval_worker import locate_training

    contract = plan["probe_recovery"]
    bundle = stage / "bundle"
    ec = json.loads((bundle / "evaluation/config.json").read_text())
    pending_ids(contract, ec["panels"]["h20"])
    if (
        plan.get("training") is not False
        or contract != json.loads((bundle / "probe-recovery.json").read_text())
        or plan["training_seconds"] != 0
        or ("asr20" in ec["panels"] and not contract.get("all_panels_unstarted"))
    ):
        raise ValueError("Probe recovery cannot train or change the panel")
    spec = contract["checkpoint"]
    parent = locate_training(
        "/kaggle/input", spec, flat_destination=stage / "recovered-training"
    )
    bounded(
        [
            sys.executable,
            str(stage / "scripts/v2010_runtime.py"),
            "--bundle",
            str(bundle),
            "--base",
            str(stage / "base"),
            "--adapter",
            str(parent / spec["adapter_directory"]),
            "--output",
            str(work / "probe"),
        ],
        work / "probe.log",
        dict(env, CUDA_VISIBLE_DEVICES="0"),
        deadline,
    )


def unresolved_outcome(sid, progress):
    if (
        progress.get("calls_journaled") is not True
        or progress.get("pending_tool_call") is not None
        or not isinstance(progress.get("state_hash"), str)
        or not isinstance(progress.get("tool_calls"), list)
    ):
        raise ValueError("Interrupted probe has an unresolved actual tool call")
    # The failed parent's log proves cleanup failure but does not preserve
    # its exact duration or timeout reason. Count an execution error, never
    # manufacture a success, timeout flag, elapsed duration, or new execution.
    return (
        {
            "id": sid,
            "tool_calls": progress["tool_calls"],
            "state_hash": progress["state_hash"],
        },
        {
            "id": sid,
            "stop_reason": "recovered_unresolved_attempt",
            "timed_out": False,
            "execution_error": True,
            "elapsed_seconds": None,
            "elapsed_seconds_known": False,
            "actual_calls_complete": True,
            "tool_completion_known": True,
            "state_hash_known": True,
            "trace": [],
        },
    )


def failed_recovery_cost(records, contract):
    """Charge terminal attempts that failed before producing any new probe."""
    from v20_score_g0 import sha

    charged, seen, evidence = 0.0, set(), []
    for record in records:
        plan_path, collected = Path(record["plan"]), Path(record["collected"])
        plan = json.loads(plan_path.read_text())
        collection = json.loads((collected / "collection.json").read_text())
        old = plan.get("probe_recovery", {})
        if (
            plan["job"] in seen
            or plan.get("training") is not False
            or collection["job"] != plan["job"]
            or collection["remote_status"] != "ERROR"
            or old.get("parent_plan_sha256") != contract["parent_plan_sha256"]
            or old.get("checkpoint") != contract["checkpoint"]
            or any(p.stat().st_size for p in collected.glob("probe/h20*.jsonl"))
        ):
            raise ValueError("Failed recovery must have no newly completed probe")
        costs = [collection["gpu_hours_actual"] * 3600]
        wall = collected / "wall-result.json"
        if wall.exists():
            costs.append(json.loads(wall.read_text())["elapsed_seconds"])
        if any(not math.isfinite(v) or v < 0 for v in costs):
            raise ValueError("Invalid failed recovery cost")
        seen.add(plan["job"])
        cost = max(costs)
        charged += cost
        evidence.append(
            {
                "job": plan["job"],
                "plan_sha256": sha(plan_path),
                "collection_sha256": sha(collected / "collection.json"),
                "charged_seconds": cost,
            }
        )
    return charged, evidence


def recovered_panel(
    parent_plan, parent, recovery_plan, recovery, attempts, *, failed_recoveries=()
):
    from v20_score_g0 import collect_panel, encoded_json, sha

    parent_plan, parent, recovery_plan, recovery, attempts = map(
        Path, (parent_plan, parent, recovery_plan, recovery, attempts)
    )
    original = json.loads(parent_plan.read_text())
    plan = json.loads(recovery_plan.read_text())
    contract = plan["probe_recovery"]
    ids = encoded_json(original, "bundle/evaluation/config.json")["panels"]["h20"]
    pending = pending_ids(contract, ids)
    provenance = json.loads((recovery / "input-provenance.json").read_text())
    source_provenance = json.loads((parent / "input-provenance.json").read_text())
    original_config = encoded_json(original, "bundle/config.json")
    recovered_config = encoded_json(plan, "bundle/config.json")
    for config in (original_config, recovered_config):
        config.pop("job", None)
        config.pop("hard_wall_seconds", None)
    if (
        contract["parent_plan_sha256"] != sha(parent_plan)
        or contract["parent_job"] != original["job"]
        or contract["parent_collection_sha256"] != sha(parent / "collection.json")
        or provenance["plan_sha256"] != sha(recovery_plan)
        or provenance["file_pins"] != plan["pins"]
        or provenance["base_pins"] != source_provenance["base_pins"]
        or provenance["job"] != plan["job"]
        or contract["checkpoint"]["checkpoint_record_sha256"]
        != sha(parent / "fit/training.json")
        or contract["checkpoint"]["training_provenance_sha256"]
        != sha(parent / "input-provenance.json")
        or contract != encoded_json(plan, "bundle/probe-recovery.json")
        or original_config != recovered_config
        or original["model"] != plan["model"]
        or original["packages"] != plan["packages"]
        or plan.get("training") is not False
        or plan.get("training_seconds") != 0
        or any(
            plan["files"].get(name) != encoded
            for name, encoded in original["files"].items()
            if name.startswith("bundle/evaluation/")
        )
    ):
        raise ValueError("Recovered probe differs from its exact parent or source")
    if contract.get("all_panels_unstarted") and (
        json.loads((parent / "collection.json").read_text())["remote_status"] != "ERROR"
        or any(p.stat().st_size for p in parent.glob("probe/*.jsonl"))
    ):
        raise ValueError("Unstarted recovery cannot discard earlier probe evidence")
    for name, expected in contract["attempts_sha256"].items():
        path = (attempts / name).resolve()
        if not path.is_relative_to(attempts.resolve()) or sha(path) != expected:
            raise ValueError("Original attempt evidence changed")
    left = collect_panel([parent / "probe/h20.jsonl"], contract["completed_ids"])
    right = collect_panel([recovery / "probe/h20.jsonl"], pending)
    if not left["complete"] or not right["complete"]:
        raise ValueError("Keep partial probe recovery before further inference")
    predictions = left["predictions"] | right["predictions"]
    traces = left["traces"] | right["traces"]
    for offset, sid in enumerate(
        contract["interrupted_ids"], len(contract["completed_ids"])
    ):
        attempt = attempts / f"probe/h20-attempts/{offset:06d}"
        if (attempt / "outcome.json").exists() or (attempt / "result.json").exists():
            raise ValueError("Do not discard a durable outcome")
        if json.loads((attempt / "input.json").read_text())["id"] != sid:
            raise ValueError("Interrupted attempt ID changed")
        predictions[sid], traces[sid] = unresolved_outcome(
            sid, json.loads((attempt / "progress.json").read_text())
        )
    collection = json.loads((recovery / "collection.json").read_text())
    wall = json.loads((recovery / "wall-result.json").read_text())
    costs = [collection["gpu_hours_actual"] * 3600, wall["elapsed_seconds"]]
    if collection["job"] != plan["job"] or any(
        not math.isfinite(v) or v < 0 for v in costs
    ):
        raise ValueError("Invalid probe recovery cost")
    failed_cost, failed_evidence = failed_recovery_cost(failed_recoveries, contract)
    return {
        "complete": True,
        "expected": 20,
        "predictions": predictions,
        "traces": traces,
        "artifacts_sha256": left["artifacts_sha256"] | right["artifacts_sha256"],
        "missing_prediction_ids": [],
        "missing_trace_ids": [],
    }, {
        "job": plan["job"],
        "plan_sha256": sha(recovery_plan),
        "collection_sha256": sha(recovery / "collection.json"),
        "charged_seconds": max(costs) + failed_cost,
        "failed_attempts": failed_evidence,
        "preserved_completed": len(left["predictions"]),
        "preserved_failed": len(contract["interrupted_ids"]),
        "new_samples": len(pending),
        "training_repeated": False,
        "timing_complete": not contract["interrupted_ids"],
        "all_panels_unstarted": contract.get("all_panels_unstarted") is True,
    }

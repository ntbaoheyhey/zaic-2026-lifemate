"""Score one retained stability boundary locally and prepare approved resumes."""

from __future__ import annotations

import argparse
import base64
import copy
import json
import math
from pathlib import Path

from v20_score_g0 import collect_panel, encoded_json, rollout_metric
from v2010_stable import (
    budget,
    evaluation_reserve,
    fingerprint,
    guard_verdict,
    recipe,
    sha,
    source_order,
)

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def boundary(plan, config, training, steps, quality, collection, wall):
    """Bind exact source coverage and cumulative cost before permitting more work."""
    saved = dict(training["source_config"])
    saved.pop("resume_directory", None)
    saved.pop("warm_start_directory", None)
    if saved != config or collection["job"] != plan["job"]:
        raise ValueError("Collected training or account charge differs from the plan")
    prior = plan.get("continuation", {})
    position = prior.get("next_position", {"epoch": 0, "cursor": 0})
    count = len(config["source_ids"])
    state = training["guard"]
    if state["fingerprint"] != fingerprint(config):
        raise ValueError("Training fingerprint changed")
    if state["epoch"] != position["epoch"] or training["epoch"] != state["epoch"] + 1:
        raise ValueError("Training repeated or skipped an epoch")
    start, end = position["cursor"], state["cursor"]
    limit = 240 if config.get("authorization") == "USER-APPROVED v21" else 800
    if not start < end <= min(count, start + limit):
        raise ValueError("Empty or excessive guard segment")
    order = source_order(count, state["epoch"])
    expected = [config["source_ids"][i] for i in order[start:end]]
    if [r["source"] for r in steps] != expected or [
        r["position"] for r in steps
    ] != list(range(start, end)):
        raise ValueError("Segment repeated, reordered or skipped sources")
    if any(r["epoch"] != training["epoch"] for r in steps):
        raise ValueError("Mixed training epochs")
    complete = end == count
    next_position = {
        "epoch": state["epoch"] + int(complete),
        "cursor": 0 if complete else end,
    }
    if training["complete"] != complete or training["next_position"] != next_position:
        raise ValueError("Epoch completion receipt changed")
    if training["segment_sources"] != len(steps) or state["sources_seen"] != prior.get(
        "sources_seen", 0
    ) + len(steps):
        raise ValueError("Cumulative training coverage changed")
    costs = [
        collection["gpu_hours_actual"] * 3600,
        wall["elapsed_seconds"],
        prior.get("charged_seconds", 0),
    ]
    if any(not math.isfinite(v) or v < 0 for v in costs):
        raise ValueError("Invalid measured GPU charge")
    if wall["hard_budget_seconds"] != plan["hard_wall_seconds"]:
        raise ValueError("Segment wall cap changed")
    charged = max(costs[:2]) + costs[2]
    remaining = max(0, math.floor(budget(config) - charged))
    reserved = evaluation_reserve(config)
    selection = {}
    if config.get("authorization") == "USER-APPROVED v21":
        from v21_training import select

        selection = select(prior.get("probe_history", []), quality, plan["job"], state)
        verdict = selection["guard_status"]
    else:
        verdict = guard_verdict({**quality, "samples": quality["expected"]}, state)
    if (
        max(costs[:2]) > plan["hard_wall_seconds"]
        or remaining < reserved
        or not remaining
    ):
        verdict = "BUDGET_STOP"
    report = {
        **selection,
        "job": plan["job"],
        "arm": config["fit_arm"],
        "guard_status": verdict,
        "epoch": training["epoch"],
        "epoch_complete": complete,
        "next_position": next_position,
        "sources_seen": state["sources_seen"],
        "segment_sources": len(steps),
        "charged_seconds": charged,
        "remaining_seconds": remaining,
        "requires_epoch_gate": complete and next_position["epoch"] < config["epochs"],
        "continuation_eligible": verdict == "CONTINUE"
        and remaining > reserved + 1800
        and not complete
        and (
            config.get("initiative") != "I18"
            or (state["sources_seen"] >= 800 and quality.get("execution_errors") == 0)
        ),
        "last200_mean_loss": state.get("last200_mean_loss"),
        "loss_running_minimum": state.get("loss_running_minimum"),
        "loss_guard_stop": state["loss_guard_stop"],
        "h20": {
            k: quality.get(k)
            for k in ("complete", "score", "timeouts", "execution_errors")
        },
        "g1_pass": False,
        "g3_training_complete": config.get("variant") == "G3"
        and complete
        and verdict == "CONTINUE",
        "public_evaluation_reserved_seconds": reserved,
        "probe_scope": "training_diagnostic"
        if config.get("variant") == "G3"
        else "clean_heldout",
        "promotion": False,
    }
    if config.get("initiative") == "I23":
        from v2010_head import pilot_pass

        frozen = training.get("frozen_head", {})
        if not frozen.get("before") or frozen.get("before") != frozen.get("after"):
            raise ValueError("I23 lacks immutable head evidence")
        report["pilot_pass"] = prior.get("pilot_pass") is True or pilot_pass(report)
        report["continuation_eligible"] &= report["pilot_pass"]
    if config.get("initiative") in {"I24", "I25"}:
        from v2010_dose import pilot_pass

        report["pilot_pass"] = prior.get("pilot_pass") is True or pilot_pass(report)
        report["continuation_eligible"] &= report["pilot_pass"]
    return report


def score(plan_path, collected, root, output, *, recovery=None):
    plan_path, collected, root, output = map(Path, (plan_path, collected, root, output))
    if output.exists():
        raise ValueError("Never repeat or overwrite a boundary verdict")
    plan = json.loads(plan_path.read_text())
    config = encoded_json(plan, "bundle/config.json")
    messages = [
        json.loads(line)
        for line in base64.b64decode(
            plan["files"]["bundle/messages.jsonl"]
        ).splitlines()
    ]
    recipe(config, messages)
    provenance = json.loads((collected / "input-provenance.json").read_text())
    if (
        provenance["plan_sha256"] != sha(plan_path)
        or provenance["file_pins"] != plan["pins"]
        or provenance["job"] != plan["job"]
    ):
        raise ValueError("Remote training source differs from its immutable plan")
    receipt_path = collected / "fit/resume-receipt.json"
    receipt = json.loads(receipt_path.read_text())
    for name in ("training.json", "steps.jsonl", "loss-guard.jsonl"):
        if sha(collected / "fit" / name) != receipt["files_sha256"][name]:
            raise ValueError("Training record differs from the remote resume receipt")
    training = json.loads((collected / "fit/training.json").read_text())
    if (
        receipt["fingerprint"] != fingerprint(config)
        or receipt["next_position"] != training["next_position"]
    ):
        raise ValueError("Remote continuation boundary changed")
    for name, expected in training["adapter_sha256"].items():
        if receipt["files_sha256"].get("adapter/" + name) != expected:
            raise ValueError("Remote adapter differs from the trained checkpoint")
    if "optimizer.pt" not in receipt["files_sha256"]:
        raise ValueError("Missing retained optimizer")
    evaluation = encoded_json(plan, "bundle/evaluation/config.json")
    ids = evaluation["panels"]["h20"]
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    panel = collect_panel([collected / "probe/h20.jsonl"], ids)
    recovery_context = None
    if recovery is not None:
        from v21_probe_recovery import recovered_panel

        panel, recovery_context = recovered_panel(plan_path, collected, **recovery)
    quality = rollout_metric(
        panel,
        ids,
        root,
        raw,
        tools_from_catalog(root, "train"),
        load_runtime(root, "train"),
    )
    report = boundary(
        plan,
        config,
        training,
        [
            json.loads(line)
            for line in (collected / "fit/steps.jsonl").read_text().splitlines()
        ],
        quality,
        json.loads((collected / "collection.json").read_text()),
        json.loads((collected / "wall-result.json").read_text()),
    )
    if recovery_context:
        report["probe_recovery"] = recovery_context
        report["charged_seconds"] += recovery_context["charged_seconds"]
        report["remaining_seconds"] = max(
            0, math.floor(budget(config) - report["charged_seconds"])
        )
        report["continuation_eligible"] &= (
            report["remaining_seconds"] > evaluation_reserve(config) + 1800
        )
        if report["remaining_seconds"] <= evaluation_reserve(config):
            report["guard_status"] = "BUDGET_STOP"
    report.update(plan_sha256=sha(plan_path), receipt_sha256=sha(receipt_path))
    asr_quality = None
    if "asr20" in evaluation["panels"]:
        asr_ids = evaluation["panels"]["asr20"]
        asr_collected = (
            Path(recovery["recovery"])
            if recovery_context and recovery_context["all_panels_unstarted"]
            else collected
        )
        asr_quality = rollout_metric(
            collect_panel([asr_collected / "probe/asr20.jsonl"], asr_ids),
            asr_ids,
            root,
            raw,
            tools_from_catalog(root, "train"),
            load_runtime(root, "train"),
        )
        report["asr20"] = {
            k: asr_quality[k]
            for k in ("complete", "score", "timeouts", "execution_errors")
        }
        report["asr20_scope"] = (
            "cached ASR2 text; excludes ASR runtime cost; descriptive"
        )
    output.mkdir(parents=True)
    if asr_quality is not None:
        atomic_json(output / "asr20.json", asr_quality)
    atomic_json(output / "h20.json", quality)
    report["quality_sha256"] = sha(output / "h20.json")
    atomic_json(output / "report.json", report)
    return report


def prepare_resume(repo, parent_plan, verdict, output, *, epoch_verdict=None):
    from v208_prepare import seal

    repo, parent_plan, verdict, output = map(Path, (repo, parent_plan, verdict, output))
    report = json.loads((verdict / "report.json").read_text())
    if report["plan_sha256"] != sha(parent_plan) or report["quality_sha256"] != sha(
        verdict / "h20.json"
    ):
        raise ValueError("Saved guard verdict changed")
    epoch_contract = {}
    if report["epoch_complete"] and epoch_verdict is not None:
        from v2010_epoch import resume_contract

        epoch_contract = resume_contract(parent_plan, verdict, epoch_verdict)
        report.update(epoch_contract)
    if (
        not report["continuation_eligible"]
        or report["guard_status"] != "CONTINUE"
        or (report["epoch_complete"] and not epoch_contract)
    ):
        raise ValueError("Guard, full-epoch gate or budget forbids this continuation")
    plan = copy.deepcopy(json.loads(parent_plan.read_text()))
    inherited_gate = {
        key: plan.get("continuation", {})[key]
        for key in ("epoch_one_gate", "epoch_gate_sha256")
        if key in plan.get("continuation", {})
    }
    config = encoded_json(plan, "bundle/config.json")
    cap = min(
        12600, math.floor(report["remaining_seconds"] - evaluation_reserve(config))
    )
    config.update(job=output.name, hard_wall_seconds=cap)
    content = json.dumps(config).encode()
    import hashlib

    plan["files"]["bundle/config.json"] = base64.b64encode(content).decode()
    plan["pins"]["bundle/config.json"] = hashlib.sha256(content).hexdigest()
    plan.update(
        job=output.name,
        hard_wall_seconds=cap,
        training_seconds=min(11000, cap - 1600),
        continuation={
            k: report[k]
            for k in (
                "guard_status",
                "receipt_sha256",
                "next_position",
                "sources_seen",
                "charged_seconds",
                "remaining_seconds",
            )
        },
    )
    plan["continuation"].update(
        parent_job=report["job"], decision_sha256=sha(verdict / "report.json")
    )
    plan["continuation"].update(inherited_gate)
    if config.get("authorization") == "USER-APPROVED v21":
        plan["continuation"]["probe_history"] = report["probe_history"]
    if config.get("initiative") in {"I23", "I24", "I25"}:
        if report.get("pilot_pass") is not True:
            raise ValueError("Initiative continuation requires its measured pilot pass")
        plan["continuation"]["pilot_pass"] = True
    plan["continuation"].update(
        {
            key: value
            for key, value in epoch_contract.items()
            if key in ("epoch_one_gate", "epoch_gate_sha256")
        }
    )
    updated = ["scripts/v2010_runtime.py", "scripts/v2010_stable.py"]
    if config.get("authorization") == "USER-APPROVED v21":
        updated.extend(["scripts/v21_training.py", "scripts/v21_probe_recovery.py"])
    if config.get("variant") == "G3":
        updated.append(
            "scripts/v21_g3_lite.py"
            if config.get("authorization") == "USER-APPROVED v21"
            else "scripts/v2010_g3.py"
        )
    if config.get("initiative") == "I18":
        updated.append("scripts/v2010_tail.py")
    for name in updated:
        content = (repo / name).read_bytes()
        plan["files"][name] = base64.b64encode(content).decode()
        plan["pins"][name] = hashlib.sha256(content).hexdigest()
    return seal(plan, (repo / "scripts/v20_g0_worker.py").read_bytes(), output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan-path", "collected", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(score(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()

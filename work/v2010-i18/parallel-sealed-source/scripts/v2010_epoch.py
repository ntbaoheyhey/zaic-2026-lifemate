"""Bind full held-out evaluation and epoch-two resumes to guarded S arms."""

from __future__ import annotations

import json
import math
from pathlib import Path

from v2010_stable import CAPS, sha

from lifemate.run_io import atomic_json


def load(path):
    return json.loads(Path(path).read_text())


def decision(quality, context, collection, wall):
    costs = (collection["gpu_hours_actual"] * 3600, wall["elapsed_seconds"])
    if any(not math.isfinite(value) or value < 0 for value in costs):
        raise ValueError("Invalid measured epoch evaluation cost")
    if (
        collection["job"] != context["evaluation_job"]
        or wall["hard_budget_seconds"] != context["evaluation_cap_seconds"]
        or context["arm"] not in CAPS
        or context["epoch"] not in (1, 2)
        or context["guard_status"] != "CONTINUE"
    ):
        raise ValueError("Epoch evaluation differs from the guarded boundary")
    prior = context["prior_charged_seconds"]
    if not math.isfinite(prior) or not 0 <= prior < CAPS[context["arm"]]:
        raise ValueError("Invalid prior arm charge")
    charged = prior + max(costs)
    remaining = max(0, math.floor(CAPS[context["arm"]] - charged))
    cap_pass = (
        max(costs) <= context["evaluation_cap_seconds"]
        and charged <= CAPS[context["arm"]]
    )
    h150, a152 = (quality["panels"][name] for name in ("H150", "A152"))
    complete = h150["complete"] and a152["complete"]
    full_pass = (
        complete
        and all(
            math.isfinite(panel["score"]) and panel["execution_errors"] == 0
            for panel in (h150, a152)
        )
        and h150["score"] >= 60
        and a152["score"] >= 34.393463
    )
    early_pass = (
        complete
        and math.isfinite(h150["score"])
        and math.isfinite(a152["score"])
        and h150["score"] >= 45
        and a152["execution_errors"] == 0
    )
    state = (
        "BUDGET_STOP"
        if not cap_pass
        else "INCOMPLETE_STOP"
        if not complete
        else "CONTINUE"
        if early_pass
        else "STOP"
    )
    return {
        "arm": context["arm"],
        "epoch": context["epoch"],
        "parent_job": context["parent_job"],
        "evaluation_job": context["evaluation_job"],
        "epoch_gate_status": state,
        "early_gate_pass": early_pass,
        "charged_seconds": charged,
        "remaining_seconds": remaining,
        "cap_pass": cap_pass,
        "continuation_eligible": state == "CONTINUE"
        and context["epoch"] == 1
        and context["arm"] != "I18"
        and remaining > 1800,
        "g1_pass": cap_pass and full_pass,
        "g3_recipe_eligible": cap_pass and full_pass,
        "public_candidate": cap_pass and quality["public_candidate"],
        "promotion": False,
    }


def prepare(
    repo,
    parent_plan,
    collected,
    guard,
    output,
    *,
    evaluation_bundle=None,
    reuse_guard=False,
):
    from v208_prepare_g1_eval import prepare as prepare_evaluation

    repo, parent_plan, collected, guard, output = map(
        Path, (repo, parent_plan, collected, guard, output)
    )
    if output.exists():
        raise ValueError("Never overwrite an epoch evaluation preparation")
    boundary = load(guard / "report.json")
    if (
        boundary["plan_sha256"] != sha(parent_plan)
        or boundary["quality_sha256"] != sha(guard / "h20.json")
        or boundary["receipt_sha256"] != sha(collected / "fit/resume-receipt.json")
        or boundary["guard_status"] != "CONTINUE"
        or not boundary["epoch_complete"]
        or boundary["epoch"] not in (1, 2)
    ):
        raise ValueError("Require the measured complete guarded epoch")
    cap = min(10800, boundary["remaining_seconds"])
    if cap <= 1800:
        raise ValueError("Arm budget cannot support full held-out evaluation")
    context = {
        "parent_job": boundary["job"],
        "parent_plan_sha256": sha(parent_plan),
        "guard_report_sha256": sha(guard / "report.json"),
        "parent_receipt_sha256": boundary["receipt_sha256"],
        "arm": boundary["arm"],
        "epoch": boundary["epoch"],
        "guard_status": "CONTINUE",
        "evaluation_job": output.name,
        "evaluation_cap_seconds": cap,
        "prior_charged_seconds": boundary["charged_seconds"],
        "sources_seen": boundary["sources_seen"],
        "next_position": boundary["next_position"],
    }
    report = prepare_evaluation(
        repo,
        parent_plan,
        collected,
        "adapter",
        1.0,
        "untied-merge-cache-i10",
        output,
        hard_wall_seconds=cap,
        evaluation_bundle=evaluation_bundle,
        epoch_guard=guard if reuse_guard else None,
    )
    report.update(
        authorization="USER-APPROVED v20.10",
        arm=boundary["arm"] + "-EPOCH" + str(boundary["epoch"]),
        worker_file="eval-worker.py",
        required_quota_hours=cap / 3600,
    )
    atomic_json(output / "epoch-context.json", context)
    report["epoch_context_sha256"] = sha(output / "epoch-context.json")
    atomic_json(output / "preflight.json", report)
    return report


def score(
    parent_plan,
    guard,
    evaluation_job,
    collected,
    root,
    output,
    *,
    evaluation_bundle=None,
    parent_collected=None,
):
    from v20_score_g0 import encoded_json
    from v20_score_g1 import score as score_quality

    parent_plan, guard, evaluation_job, collected, root, output = map(
        Path, (parent_plan, guard, evaluation_job, collected, root, output)
    )
    if output.exists():
        raise ValueError("Never repeat or overwrite an epoch verdict")
    context = load(evaluation_job / "epoch-context.json")
    preflight = load(evaluation_job / "preflight.json")
    eval_plan = load(evaluation_job / "plan.local.json")
    boundary = load(guard / "report.json")
    if (
        context["parent_plan_sha256"] != sha(parent_plan)
        or context["guard_report_sha256"] != sha(guard / "report.json")
        or context["prior_charged_seconds"] != boundary["charged_seconds"]
        or context["parent_receipt_sha256"] != boundary["receipt_sha256"]
        or preflight["epoch_context_sha256"]
        != sha(evaluation_job / "epoch-context.json")
    ):
        raise ValueError("Epoch support or cumulative budget changed")
    provenance = load(collected / "input-provenance.json")
    if (
        provenance["job"] != eval_plan["job"]
        or provenance["parent_job"] != context["parent_job"]
        or provenance["plan_sha256"] != sha(evaluation_job / "plan.local.json")
        or provenance["file_pins"] != eval_plan["pins"]
        or provenance["spec_sha256"] != sha(collected / "g1-spec.json")
        or provenance["spec_sha256"] != eval_plan["pins"]["spec.json"]
    ):
        raise ValueError("Evaluation does not match its sealed inputs")
    config = encoded_json(load(parent_plan), "bundle/config.json")
    if config["fit_arm"] != context["arm"]:
        raise ValueError("Wrong stability arm")
    bundle = (
        Path(evaluation_bundle)
        if evaluation_bundle is not None
        else parent_plan.parents[3] / "outputs/handoff/v20/g1-evaluation-input-01"
    )
    spec = load(collected / "g1-spec.json")
    if "epoch_guard_reuse" in spec:
        from v2010_epoch_reuse import score as score_reused

        if parent_collected is None or spec["epoch_guard_reuse"]["guard_sha256"] != sha(
            guard / "report.json"
        ):
            raise ValueError("Exact retained epoch guard outputs are required")
        quality = score_reused(
            collected,
            parent_collected,
            bundle,
            root,
            collected / "g1-spec.json",
            output / "quality",
        )
    else:
        quality = score_quality(
            collected, bundle, root, collected / "g1-spec.json", output / "quality"
        )
    report = decision(
        quality,
        context,
        load(collected / "collection.json"),
        load(collected / "wall-result.json"),
    )
    atomic_json(output / "context.json", context)
    atomic_json(output / "collection.json", load(collected / "collection.json"))
    atomic_json(output / "wall.json", load(collected / "wall-result.json"))
    report.update(
        parent_plan_sha256=sha(parent_plan),
        guard_report_sha256=sha(guard / "report.json"),
        quality_sha256=sha(output / "quality/report.json"),
        context_sha256=sha(output / "context.json"),
        spec_sha256=sha(collected / "g1-spec.json"),
    )
    atomic_json(output / "report.json", report)
    return report


def resume_contract(parent_plan, guard, verdict):
    parent_plan, guard, verdict = map(Path, (parent_plan, guard, verdict))
    report, context = load(verdict / "report.json"), load(verdict / "context.json")
    if (
        report["parent_plan_sha256"] != sha(parent_plan)
        or report["guard_report_sha256"] != sha(guard / "report.json")
        or report["quality_sha256"] != sha(verdict / "quality/report.json")
        or report["context_sha256"] != sha(verdict / "context.json")
    ):
        raise ValueError("Saved epoch continuation evidence changed")
    expected = decision(
        load(verdict / "quality/report.json"),
        context,
        load(verdict / "collection.json"),
        load(verdict / "wall.json"),
    )
    if (
        any(report.get(key) != value for key, value in expected.items())
        or not expected["continuation_eligible"]
    ):
        raise ValueError("Full held-out gate or arm budget forbids epoch two")
    return {
        "charged_seconds": report["charged_seconds"],
        "remaining_seconds": report["remaining_seconds"],
        "continuation_eligible": True,
        "epoch_one_gate": "CONTINUE",
        "epoch_gate_sha256": sha(verdict / "report.json"),
    }

"""Bind the guarded epoch verdict before preparing a public inference reference."""

from __future__ import annotations

import base64
from pathlib import Path

from v2010_epoch import decision, load
from v2010_stable import sha


def prepare(parent_plan, guard, verdict, evaluation_plan, collected, repo, output):
    """Reuse completed local evidence; never repeat scoring or read public inputs."""
    from v208_public import prepare_reference

    parent_plan, guard, verdict, evaluation_plan, collected, repo, output = map(
        Path,
        (parent_plan, guard, verdict, evaluation_plan, collected, repo, output),
    )
    if output.exists():
        raise ValueError("Never overwrite a guarded public reference")
    report, context, quality = (
        load(verdict / name)
        for name in ("report.json", "context.json", "quality/report.json")
    )
    boundary, parent, evaluation = (
        load(guard / "report.json"),
        load(parent_plan),
        load(evaluation_plan),
    )
    config = load_config(parent)
    if (
        report["parent_plan_sha256"] != sha(parent_plan)
        or report["guard_report_sha256"] != sha(guard / "report.json")
        or report["quality_sha256"] != sha(verdict / "quality/report.json")
        or report["context_sha256"] != sha(verdict / "context.json")
        or report["spec_sha256"] != sha(collected / "g1-spec.json")
        or context != load(evaluation_plan.parent / "epoch-context.json")
        or context["parent_plan_sha256"] != sha(parent_plan)
        or context["guard_report_sha256"] != sha(guard / "report.json")
        or context["parent_receipt_sha256"] != boundary["receipt_sha256"]
        or context["prior_charged_seconds"] != boundary["charged_seconds"]
        or context["arm"] != config["fit_arm"]
        or context["parent_job"] != parent["job"]
        or context["evaluation_job"] != evaluation["job"]
        or evaluation["parent_job"] != parent["job"]
        or boundary["job"] != parent["job"]
        or boundary["arm"] != context["arm"]
        or boundary["guard_status"] != "CONTINUE"
        or boundary["epoch_complete"] is not True
        or boundary["epoch"] != context["epoch"]
        or boundary["quality_sha256"] != sha(guard / "h20.json")
    ):
        raise ValueError("Public handoff differs from the saved guarded epoch")
    expected = decision(
        quality,
        context,
        load(verdict / "collection.json"),
        load(verdict / "wall.json"),
    )
    if (
        any(report.get(key) != value for key, value in expected.items())
        or not expected["public_candidate"]
    ):
        raise ValueError("Epoch quality or cumulative arm budget forbids public")
    return prepare_reference(
        evaluation_plan, collected, verdict / "quality/report.json", repo, output
    )


def load_config(plan):
    import json

    return json.loads(
        base64.b64decode(plan["files"]["bundle/config.json"], validate=True)
    )

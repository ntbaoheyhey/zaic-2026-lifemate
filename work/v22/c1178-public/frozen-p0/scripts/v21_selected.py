"""Prepare A152 for probe-selected v21 checkpoints, including stopped arms."""

import json
from pathlib import Path

from v20_g1_evaluate import sha
from v208_prepare_g1_eval import prepare as prepare_evaluation

from lifemate.run_io import atomic_json


def selected_jobs(report):
    selected = [report["best_probe"]["job"]]
    second = report.get("second_probe")
    if second and report["best_probe"]["score"] - second["score"] <= 3:
        selected.append(second["job"])
    return selected


def prepare(repo, parent_plan, collected, selection, output, *, alpha=1.0):
    repo, parent_plan, collected, selection, output = map(
        Path, (repo, parent_plan, collected, selection, output)
    )
    plan = json.loads(parent_plan.read_text())
    report = json.loads((selection / "report.json").read_text())
    if (
        plan.get("authorization") != "USER-APPROVED v21"
        or report["quality_sha256"] != sha(selection / "h20.json")
        or plan["job"] not in selected_jobs(report)
        or alpha not in (0.35, 0.5, 0.7, 1.0)
    ):
        raise ValueError("Require a measured best or nearby second v21 checkpoint")
    # A stopped later checkpoint can select an earlier best checkpoint.
    # Every selected checkpoint is still verified against its own saved source.
    result = prepare_evaluation(
        repo,
        parent_plan,
        collected,
        "adapter",
        alpha,
        "untied-merge-cache-i10",
        output,
        hard_wall_seconds=5400,
        evaluation_bundle=repo / "outputs/handoff/v20/g1-evaluation-input-02",
    )
    result.update(
        arm=report["arm"] + "-A152",
        worker_file="eval-worker.py",
        required_quota_hours=1.5,
        probe_selection_sha256=sha(selection / "report.json"),
    )
    atomic_json(output / "preflight.json", result)
    return result

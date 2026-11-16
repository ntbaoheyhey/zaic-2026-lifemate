"""Score the registered I13 matched-prefix pilot from immutable local evidence."""

from __future__ import annotations

import argparse
import base64
import json
import math
import statistics
from pathlib import Path

from v20_score_g0 import collect_panel, encoded_json, rollout_metric, sha
from v208_lr_pilot import recipe

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def read_steps(path):
    """Training logs identify an attempt by source, epoch and attempt, not id."""
    return [
        json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()
    ]


def pilot_verdict(ids, steps, baseline, panel, hours, wall_seconds):
    expected = ids[: len(steps)]
    if len(ids) != 1600 or len(set(ids)) != 1600 or len(baseline) < 1600:
        raise ValueError("Require the original 1600-source matched prefix")
    if [r["source"] for r in baseline[:1600]] != ids:
        raise ValueError("Baseline differs from the preregistered order")
    if len(steps) > 1600 or [r["source"] for r in steps] != expected:
        raise ValueError("Pilot repeated, reordered or changed training sources")
    if any(r["epoch"] != 1 or r["attempt"] != i for i, r in enumerate(steps, 1)):
        raise ValueError("Pilot must stop after the first matched prefix")
    if any(not math.isfinite(x) or x < 0 for x in (hours, wall_seconds)):
        raise ValueError("Invalid measured pilot cost")
    baseline_losses = [r["loss"] for r in baseline[1400:1600]]
    if any(not math.isfinite(x) or x < 0 for x in baseline_losses):
        raise ValueError("Invalid saved baseline losses")
    baseline_mean = statistics.mean(baseline_losses)
    finite_losses = all(math.isfinite(r["loss"]) and r["loss"] >= 0 for r in steps)
    complete = len(steps) == 1600 and panel["complete"]
    tail_mean = (
        statistics.mean(r["loss"] for r in steps[-200:])
        if len(steps) == 1600 and finite_losses
        else None
    )
    cap_pass = hours <= 4 and wall_seconds <= 14400
    passed = (
        complete
        and cap_pass
        and tail_mean is not None
        and tail_mean <= baseline_mean / 2
        and math.isfinite(panel["score"])
        and panel["score"] >= 50
        and panel["execution_errors"] == 0
    )
    return {
        "status": "PASS" if passed else "INCOMPLETE" if not complete else "FAIL",
        "training_sources": len(steps),
        "finite_losses": finite_losses,
        "baseline_last200_mean_loss": baseline_mean,
        "pilot_last200_mean_loss": tail_mean,
        "loss_threshold": baseline_mean / 2,
        "h50": {
            k: panel.get(k)
            for k in ("complete", "score", "execution_errors", "timeouts")
        },
        "gpu_hours_actual": hours,
        "wall_seconds": wall_seconds,
        "cap_pass": cap_pass,
        "full_fit_pilot_pass": passed,
        "g1_pass": False,
        "g3_recipe_eligible": False,
        "promotion": False,
    }


def score(repo, plan_path, collected, root, output):
    repo, plan_path, collected, root, output = map(
        Path, (repo, plan_path, collected, root, output)
    )
    if output.exists():
        raise ValueError("Never overwrite a pilot verdict")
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
        provenance["job"] != plan["job"]
        or provenance["plan_sha256"] != sha(plan_path)
        or provenance["file_pins"] != plan["pins"]
        or provenance["model"] != plan["model"]
    ):
        raise ValueError("Collected pilot differs from its sealed inputs")
    parent_job = config["baseline_parent_job"]
    parent_plan = repo / "kaggle/jobs" / parent_job / "plan.local.json"
    parent = repo / "outputs/kaggle" / parent_job / "collected"
    if sha(parent_plan) != config["baseline_plan_sha256"]:
        raise ValueError("Saved baseline plan changed")
    parent_provenance = json.loads((parent / "input-provenance.json").read_text())
    if provenance["base_pins"] != parent_provenance["base_pins"]:
        raise ValueError("Pilot base differs from the matched baseline")
    baseline = read_steps(parent / "fit/steps.jsonl")
    steps = read_steps(collected / "fit/steps.jsonl")
    training = json.loads((collected / "fit/training.json").read_text())
    if training["source_config"] != config or training["attempts"] != len(steps):
        raise ValueError("Pilot training receipt changed")
    evaluation = encoded_json(plan, "bundle/evaluation/config.json")
    ids = evaluation["panels"]["h50"]
    panel = collect_panel([collected / "probe/h50.jsonl"], ids)
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    quality = rollout_metric(
        panel,
        ids,
        root,
        raw,
        tools_from_catalog(root, "train"),
        load_runtime(root, "train"),
    )
    collection = json.loads((collected / "collection.json").read_text())
    wall = json.loads((collected / "wall-result.json").read_text())
    if collection["job"] != plan["job"] or wall["hard_budget_seconds"] != 14400:
        raise ValueError("Pilot collection or wall budget changed")
    report = pilot_verdict(
        config["source_ids"],
        steps,
        baseline,
        quality,
        collection["gpu_hours_actual"],
        wall["elapsed_seconds"],
    )
    report.update(job=plan["job"], plan_sha256=sha(plan_path), baseline_job=parent_job)
    output.mkdir(parents=True)
    atomic_json(output / "h50.json", quality)
    atomic_json(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "plan-path", "collected", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(score(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()

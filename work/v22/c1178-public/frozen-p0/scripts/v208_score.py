"""Score v20.8 fit epochs and the local-only G1 continuation decision."""

from __future__ import annotations

import argparse
import json
import math
import tempfile
from pathlib import Path

from v20_prepare_g1_eval_spec import prepare as prepare_spec
from v20_score_g0 import (
    collect_panel,
    encoded_json,
    fit_verdict,
    rollout_metric,
    sha,
    teacher_metric,
)
from v20_score_g1 import score as score_g1
from v208_fit import AUTHORIZATION, epoch_one_gate

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def verified_plan(plan_path, collected):
    plan = json.loads(Path(plan_path).read_text())
    receipt = json.loads((Path(collected) / "input-provenance.json").read_text())
    if (
        receipt["job"] != plan["job"]
        or receipt["plan_sha256"] != sha(plan_path)
        or receipt["file_pins"] != plan["pins"]
        or receipt["model"] != plan["model"]
    ):
        raise ValueError("Collected run differs from its approved plan")
    config = encoded_json(plan, "bundle/config.json")
    if config.get("authorization") != AUTHORIZATION:
        raise ValueError("Not an approved v20.8 run")
    return plan, config


def continuation_decision(report, boundary, spec, wall, config, actual_hours=None):
    """An early continue verdict is independent of final G1/public promotion."""
    if config["fit_arm"] != "G1-B" or boundary["rule"] != config["epoch_one_gate"]:
        raise ValueError("Epoch-one gate changed")
    if boundary["epoch"] != 1 or boundary["training_continued"]:
        raise ValueError("Expected a stopped epoch-one boundary")
    cap = config["hard_wall_seconds"]
    if (
        cap > 43200
        or boundary["original_attempt_cap_seconds"] != cap
        or wall["hard_budget_seconds"] != cap
    ):
        raise ValueError("Original attempt budget changed")
    elapsed = wall["elapsed_seconds"]
    if (
        not isinstance(elapsed, (int, float))
        or not math.isfinite(elapsed)
        or elapsed < 0
    ):
        raise ValueError("Invalid measured attempt duration")
    charged = elapsed
    if actual_hours is not None:
        if not math.isfinite(actual_hours) or actual_hours < 0:
            raise ValueError("Invalid measured GPU usage")
        charged = max(charged, actual_hours * 3600)
    panels = report["panels"]
    verdict = epoch_one_gate(panels["H150"], panels["A152"])
    if not (
        boundary["epoch_complete"]
        and boundary["state"] == "AWAIT_LOCAL_EPOCH_ONE_GATE"
        and spec["checkpoint_complete"]
        and spec["adapter_directory"] == "fit/epoch-001"
        and spec["alpha"] == 1.0
    ):
        verdict = "INCOMPLETE_STOP"
    return {
        "early_gate": verdict,
        "g1_gate": report["status"],
        "g3_recipe_eligible": report["g3_recipe_eligible"],
        "public_candidate": report["public_candidate"],
        "promotion": False,
        "original_attempt_cap_seconds": cap,
        "charged_seconds": charged,
        "remaining_seconds": max(0, math.floor(cap - charged)),
        "continuation_eligible": verdict == "CONTINUE" and charged < cap,
        "checkpoint_complete": spec["checkpoint_complete"],
        "h150": {
            k: panels["H150"].get(k)
            for k in ("complete", "score", "execution_errors", "timeouts")
        },
        "a152": {
            k: panels["A152"].get(k)
            for k in ("complete", "score", "execution_errors", "timeouts")
        },
    }


def score_epoch_one(repo, collected, root, plan_path, output):
    repo, collected, output = map(Path, (repo, collected, output))
    if output.exists():
        raise ValueError("Never overwrite a gate verdict")
    plan, config = verified_plan(plan_path, collected)
    if config["fit_arm"] != "G1-B":
        raise ValueError("Require a G1-B epoch-one result")
    spec_path = collected / "epoch-001-spec.json"
    spec = json.loads(spec_path.read_text())
    bundle = repo / "outputs/handoff/v20/g1-evaluation-input-01"
    with tempfile.TemporaryDirectory() as tmp:
        expected = prepare_spec(
            collected,
            plan_path,
            "epoch-001" if spec["checkpoint_complete"] else "adapter",
            bundle,
            repo / "models/v7-b-asr2-fp16-01/run.json",
            1.0,
            Path(tmp) / "expected.json",
        )
    if spec != expected:
        raise ValueError("Epoch-one evaluation differs from the saved checkpoint")
    boundary = json.loads((collected / "continuation-required.json").read_text())
    wall = json.loads((collected / "wall-result.json").read_text())
    collection = collected / "collection.json"
    actual = (
        json.loads(collection.read_text()).get("gpu_hours_actual")
        if collection.exists()
        else None
    )
    with tempfile.TemporaryDirectory() as tmp:
        report = score_g1(collected, bundle, root, spec_path, Path(tmp) / "quality")
        decision = continuation_decision(report, boundary, spec, wall, config, actual)
    (output / "quality").mkdir(parents=True)
    atomic_json(output / "quality/report.json", report)
    decision.update(
        job=plan["job"],
        plan_sha256=sha(plan_path),
        spec_sha256=sha(spec_path),
        quality_report_sha256=sha(output / "quality/report.json"),
    )
    atomic_json(output / "report.json", decision)
    return decision


def score_fit(repo, collected, root, plan_path, output):
    repo, collected, root, output = map(Path, (repo, collected, root, output))
    if output.exists():
        raise ValueError("Never overwrite a fit curve verdict")
    plan, config = verified_plan(plan_path, collected)
    if config["fit_arm"] not in ("F1", "F2"):
        raise ValueError("Require an F1/F2 fit curve")
    prepared = read_jsonl(repo / "outputs/handoff/v20/g0-data-03/G0-B.jsonl")
    expected = {
        r["id"]: {
            s["message_index"]: s["message_index"] >= r["first_current_message"]
            for s in r["spans"]
        }
        for r in prepared
    }
    if set(expected) != set(config["source_ids"]):
        raise ValueError("Fit panel source identities changed")
    evaluation_config = encoded_json(plan, "bundle/evaluation/config.json")
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    runtime, catalog = load_runtime(root, "train"), tools_from_catalog(root, "train")
    epochs = []
    for directory in sorted(collected.glob("epoch-[0-9][0-9][0-9]")):
        evaluation = directory / "evaluation"
        if not evaluation.exists():
            continue
        teacher = teacher_metric(
            collect_panel([evaluation / "teacher-forced.jsonl"], list(expected)),
            expected,
        )
        panels = {
            panel: rollout_metric(
                collect_panel(
                    [evaluation / (panel + ".jsonl")],
                    evaluation_config["panels"][panel],
                ),
                evaluation_config["panels"][panel],
                root,
                raw,
                catalog,
                runtime,
            )
            for panel in ("train100", "h50")
        }
        record = directory / "fit/training.json"
        training = json.loads(record.read_text()) if record.exists() else None
        if training and training["epochs"][-1]["epoch"] != int(directory.name[-3:]):
            raise ValueError("Fit epoch and checkpoint receipt disagree")
        epochs.append(
            {
                "epoch": int(directory.name[-3:]),
                "teacher_forced": teacher,
                "panels": panels,
                "status": fit_verdict(teacher, panels["train100"]),
                "training": {
                    k: training[k]
                    for k in ("epochs", "updates", "skipped_steps", "seconds")
                }
                if training
                else None,
            }
        )
    passing = [row["epoch"] for row in epochs if row["status"] == "PASS"]
    status = "PASS" if passing else epochs[-1]["status"] if epochs else "INCOMPLETE"
    result = {
        "job": plan["job"],
        "arm": config["fit_arm"],
        "learning_rate": config["learning_rate"],
        "plan_sha256": sha(plan_path),
        "status": status,
        "passing_epochs": passing,
        "epochs": epochs,
        "promotion": False,
    }
    output.mkdir(parents=True)
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "collected", "root", "plan", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("mode", choices=("fit", "epoch-one"))
    args = parser.parse_args()
    scorer = score_fit if args.mode == "fit" else score_epoch_one
    result = scorer(args.repo, args.collected, args.root, args.plan, args.output)
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in ("epochs", "h150", "a152")}
        )
    )


if __name__ == "__main__":
    main()

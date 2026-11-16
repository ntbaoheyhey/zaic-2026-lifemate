"""Bind standalone epoch-one evaluation to the retained G1 attempt and budget."""

from __future__ import annotations

import argparse
import base64
import json
import math
import tempfile
from pathlib import Path

from v20_prepare_g1_eval_spec import prepare as prepare_spec
from v20_score_g0 import sha
from v20_score_g1 import score as score_g1
from v208_g1_eval_worker import validate_plan
from v208_score import continuation_decision, verified_plan

from lifemate.run_io import atomic_json

PARENT_FILES = (
    "input-provenance.json",
    "fit/training.json",
    "fit/epoch-001/progress.json",
    "wall-result.json",
    "collection.json",
)


def charged_seconds(wall, collection):
    values = (wall["elapsed_seconds"], collection["gpu_hours_actual"] * 3600)
    if any(not math.isfinite(x) or x < 0 for x in values):
        raise ValueError("Invalid measured recovery cost")
    return max(values)


def recovered_context(collected, parent_plan, verdict):
    """Recheck immutable raw evidence; never invent files in the parent output."""
    collected, verdict = Path(collected), Path(verdict)
    plan, config = verified_plan(parent_plan, collected)
    receipt = json.loads((verdict / "recovery-context.json").read_text())
    spec_path = verdict / "epoch-001-spec.json"
    spec = json.loads(spec_path.read_text())
    expected_pins = {name: sha(collected / name) for name in PARENT_FILES}
    if (
        receipt["origin"] != "standalone-epoch-one-evaluation"
        or receipt["parent_plan_sha256"] != sha(parent_plan)
        or receipt["parent_files_sha256"] != expected_pins
    ):
        raise ValueError("Recovered gate parent evidence changed")
    record = json.loads((collected / "fit/training.json").read_text())
    progress = json.loads((collected / "fit/epoch-001/progress.json").read_text())
    provenance = json.loads((collected / "input-provenance.json").read_text())
    if (
        config["fit_arm"] != "G1-B"
        or record["source_config"] != config
        or len(record["epochs"]) != 1
        or record["epochs"][0]["epoch"] != 1
        or record["epochs"][0]["sources"] != len(config["source_ids"])
        or progress["epoch"] != 1
        or progress["complete"] is not True
        or spec["job"] != plan["job"]
        or spec["adapter_directory"] != "fit/epoch-001"
        or spec["checkpoint_record"] != "fit/epoch-001/progress.json"
        or spec["checkpoint_record_sha256"]
        != expected_pins["fit/epoch-001/progress.json"]
        or spec["training_provenance_sha256"] != expected_pins["input-provenance.json"]
        or spec["adapter_sha256"] != record["adapter_sha256"]
        or spec["adapter_sha256"] != progress["adapter_sha256"]
        or spec["base_sha256"] != provenance["base_pins"]
    ):
        raise ValueError("Recovery requires the same complete epoch-one checkpoint")
    evaluated = receipt["evaluation_provenance"]
    if (
        evaluated["parent_job"] != plan["job"]
        or evaluated["plan_sha256"] != receipt["evaluation_plan_sha256"]
        or evaluated["spec_sha256"] != sha(spec_path)
        or evaluated["training"] is not False
        or evaluated["evaluation_labels_uploaded"] is not False
        or evaluated["final_states_uploaded"] is not False
        or evaluated["single_gpu_per_process"] is not True
    ):
        raise ValueError("Recovery evaluation provenance changed")
    parent_wall = json.loads((collected / "wall-result.json").read_text())
    parent_collection = json.loads((collected / "collection.json").read_text())
    eval_wall = receipt["evaluation_wall"]
    if (
        parent_collection["job"] != plan["job"]
        or receipt["evaluation_collection"]["job"] != evaluated["job"]
        or parent_wall["hard_budget_seconds"] != config["hard_wall_seconds"]
        or eval_wall["hard_budget_seconds"] != receipt["evaluation_cap_seconds"]
        or not 0 < receipt["evaluation_cap_seconds"] <= 14400
    ):
        raise ValueError("Recovery attempt budget changed")
    total = charged_seconds(parent_wall, parent_collection) + charged_seconds(
        eval_wall, receipt["evaluation_collection"]
    )
    boundary = {
        "epoch": 1,
        "rule": config["epoch_one_gate"],
        "training_continued": False,
        "epoch_complete": True,
        "state": "AWAIT_LOCAL_EPOCH_ONE_GATE",
        "original_attempt_cap_seconds": config["hard_wall_seconds"],
        "origin": receipt["origin"],
    }
    wall = {
        "elapsed_seconds": total,
        "hard_budget_seconds": config["hard_wall_seconds"],
    }
    return boundary, spec, wall


def score_recovered(repo, collected, root, parent_plan, evaluation, eval_plan, output):
    repo, collected, evaluation, output = map(
        Path, (repo, collected, evaluation, output)
    )
    if output.exists():
        raise ValueError("Never overwrite a recovered gate verdict")
    parent, _ = verified_plan(parent_plan, collected)
    plan = json.loads(Path(eval_plan).read_text())
    validate_plan(plan)
    source = json.loads((evaluation / "input-provenance.json").read_text())
    spec_bytes = (evaluation / "g1-spec.json").read_bytes()
    if (
        plan["parent_job"] != parent["job"]
        or source["job"] != plan["job"]
        or source["plan_sha256"] != sha(eval_plan)
        or source["file_pins"] != plan["pins"]
        or base64.b64decode(plan["files"]["spec.json"]) != spec_bytes
    ):
        raise ValueError("Standalone evaluation differs from its approved plan")
    spec = json.loads(spec_bytes)
    bundle = repo / "outputs/handoff/v20/g1-evaluation-input-01"
    with tempfile.TemporaryDirectory() as temporary:
        temp = Path(temporary)
        expected = prepare_spec(
            collected,
            parent_plan,
            "epoch-001",
            bundle,
            repo / "models/v7-b-asr2-fp16-01/run.json",
            1.0,
            temp / "expected.json",
            inference_transform=spec.get("inference_transform", "unmerged"),
        )
        if spec != expected:
            raise ValueError("Recovered evaluation is not the retained epoch-one spec")
        (temp / "epoch-001-spec.json").write_bytes(spec_bytes)
        context = {
            "origin": "standalone-epoch-one-evaluation",
            "parent_plan_sha256": sha(parent_plan),
            "parent_files_sha256": {n: sha(collected / n) for n in PARENT_FILES},
            "evaluation_plan_sha256": sha(eval_plan),
            "evaluation_cap_seconds": plan["hard_wall_seconds"],
            "evaluation_provenance": source,
            "evaluation_wall": json.loads(
                (evaluation / "wall-result.json").read_text()
            ),
            "evaluation_collection": json.loads(
                (evaluation / "collection.json").read_text()
            ),
        }
        atomic_json(temp / "recovery-context.json", context)
        boundary, spec, wall = recovered_context(collected, parent_plan, temp)
        _, config = verified_plan(parent_plan, collected)
        quality = score_g1(
            evaluation, bundle, root, temp / "epoch-001-spec.json", temp / "quality"
        )
        decision = continuation_decision(quality, boundary, spec, wall, config)
        output.mkdir(parents=True)
        (output / "quality").mkdir()
        for name in (
            "epoch-001-spec.json",
            "recovery-context.json",
            "quality/report.json",
        ):
            (output / name).write_bytes((temp / name).read_bytes())
    decision.update(
        job=parent["job"],
        plan_sha256=sha(parent_plan),
        spec_sha256=sha(output / "epoch-001-spec.json"),
        quality_report_sha256=sha(output / "quality/report.json"),
        recovery_context_sha256=sha(output / "recovery-context.json"),
    )
    atomic_json(output / "report.json", decision)
    return decision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repo",
        "collected",
        "root",
        "parent-plan",
        "evaluation",
        "eval-plan",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            score_recovered(
                args.repo,
                args.collected,
                args.root,
                args.parent_plan,
                args.evaluation,
                args.eval_plan,
                args.output,
            )
        )
    )


if __name__ == "__main__":
    main()

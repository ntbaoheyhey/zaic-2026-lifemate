"""Run a frozen, bounded one-block R5 pilot only after all independent gates.

The plan must be frozen after the real complete-prompt R7 measurements. This
runner neither chooses the plan nor launches a supervisor or a full epoch.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

from completion_dataset import RawCompletionDataset
from r11_mlx_backward_probe import configure_training_mode, lora_configuration
from r11_pilot_gates import pilot_budget, verify_ladder, verify_recipe
from r11_pilot_trainer import train_pilot
from r11_rationalize import digest, verify_model
from render_fewshot_training import verify_paths
from train_lora import parameter_budget, real_parameter_count

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp


def read(path):
    return json.loads(Path(path).read_text())


def attempt_budget(root, attempt, config):
    """Discover every sibling attempt; callers cannot omit a failed attempt."""
    root = Path(root)
    if (
        root.is_absolute()
        or ".." in root.parts
        or not re.fullmatch(r"attempt-[0-9]{4}", attempt)
    ):
        raise ValueError("Relative pilot root and numbered attempt required")
    previous = []
    for directory in sorted(root.glob("attempt-*")):
        if directory.name != attempt:
            previous.append(read(directory / "supervisor/run.json"))
    # pilot_budget checks uniqueness, terminal state, timestamps and all limits.
    probe = pilot_budget({**config, "wall_seconds": 1}, previous)
    remaining = config["wall_seconds"] - probe["previous_seconds"]
    checked = pilot_budget({**config, "wall_seconds": remaining}, previous)
    return checked, previous


def prepare(plan_path, attempt, job):
    """Validate evidence and the actual supervisor before loading model weights."""
    plan_path = Path(plan_path)
    if plan_path.is_absolute():
        raise ValueError("Relative frozen plan required")
    plan = read(plan_path)
    if any(Path(path).is_absolute() for path in plan["input_sha256"]):
        raise ValueError("Pilot provenance must use relative paths")
    verify_paths(plan["input_sha256"])
    required = {
        "scripts/r11_run_pilot.py",
        "scripts/r11_pilot_trainer.py",
        "scripts/r11_pilot_gates.py",
        "scripts/r11_mlx_backward_probe.py",
        "scripts/r11_materialized_prefix.py",
        "scripts/completion_dataset.py",
        "scripts/completion_loss.py",
        "scripts/completion_trainer.py",
        "scripts/training_checkpoint.py",
        "outputs/splits.json",
        "outputs/p4-training-partition-01/manifest.json",
        "outputs/v8-r-agent-heldout-150-01/manifest.json",
    } | {
        plan[key]
        for key in (
            "dataset",
            "recipe_report",
            "r3_report",
            "control_plan",
            "parameter_audit",
        )
    }
    if not required <= plan["input_sha256"].keys():
        raise ValueError("Pilot plan lacks mandatory evidence/source fingerprints")
    owner = read("outputs/handoff/mac-model.lockdir/owner.json")
    if (
        read("outputs/train-state.json").get("user_paused")
        or owner.get("session") != "R"
        or owner.get("job") != job
        or job != plan["pilot_id"] + "-" + attempt
        or Path(plan["model"]).is_absolute()
        or plan["capacity"] != "last-full-attention-block"
        or plan["prompt"] != "e5"
        or plan["forward_strategy"] != "materialized-prefix"
    ):
        raise ValueError("Active R and its matching one-block E5 pilot required")
    budget, previous = attempt_budget(plan["output_root"], attempt, plan["config"])
    supervisor_path = Path(plan["output_root"]) / attempt / "supervisor/run.json"
    if read(supervisor_path) != owner:
        raise ValueError("Current attempt must have its own matching supervisor record")
    supervisor_seconds = (
        datetime.fromisoformat(owner["deadline"])
        - datetime.fromisoformat(owner["started_at"])
    ).total_seconds()
    if not 0 < supervisor_seconds <= budget["planned_seconds"] + 1:
        raise ValueError("Supervisor can exceed cumulative pilot wall budget")
    output = Path(plan["output_root"]) / attempt / "training"
    if output.exists():
        raise ValueError("Training attempt output already exists")
    model_identity = verify_model(Path(plan["model"]))
    if model_identity != plan["model_identity"]:
        raise ValueError("Pilot base differs from the frozen main checkpoint")
    ladder, ladder_hashes = verify_ladder(
        plan["probes"],
        model_identity,
        plan["selections"],
        plan["dataset"],
        plan["recipe_report"],
        mode=plan["forward_strategy"],
    )
    runtime = {
        package: version(package)
        for package in ("mlx", "mlx-lm", "numpy", "transformers")
    }
    if runtime != ladder["whole_max"]["runtime_versions"]:
        raise ValueError("Runtime changed after whole-prompt backward probe")
    original = read("outputs/splits.json")
    prepared = read("outputs/p4-training-partition-01/manifest.json")
    heldout = set(read("outputs/v8-r-agent-heldout-150-01/manifest.json")["ids"])
    allowed = set(prepared["partitions"]["train"]) - heldout
    excluded = set(prepared["partitions"]["train-heldout"]) | heldout
    if (
        prepared["dataset_sha256"] != original["dataset_sha256"]
        or allowed & excluded
        or not allowed <= set(original["partitions"]["train"])
    ):
        raise ValueError("Original train partition or heldout isolation differs")
    rows, report = read_jsonl(plan["dataset"]), read(plan["recipe_report"])
    recipe = verify_recipe(rows, report, allowed, excluded)
    r3 = read(plan["r3_report"])
    if (
        r3["samples"] != 64
        or r3["new_correct_rollout_fraction"] < 0.15
        or not r3["expand_gate_met"]
        or r3["identity"]["model_identity"] != model_identity
        or r3["identity"]["fewshot"] != report["recipe"]["bank"]
    ):
        raise ValueError("Completed R3 train pilot and matching prompt required")
    control = read(plan["control_plan"])
    verify_paths(control["input_sha256"])
    command = control["command"]
    bank = Path(command[command.index("--fewshot-bank") + 1])
    if (
        command[command.index("--model") + 1] != plan["model"]
        or command[command.index("--fewshot-token-budget") + 1] != "2048"
        or any("bm25" in item or "tool-filter" in item for item in command)
        or digest(bank / "examples.jsonl")
        != report["recipe"]["bank"]["examples_sha256"]
        or digest(bank / "manifest.json") != report["recipe"]["bank"]["manifest_sha256"]
    ):
        raise ValueError("Pilot and agent control prompt differ")
    audit = read(plan["parameter_audit"])
    counts = {
        "base_parameter_count": real_parameter_count(plan["model"]),
        "asr_parameter_count": real_parameter_count(audit["asr_path"]),
    }
    if any(audit[k] != value for k, value in counts.items()):
        raise ValueError("Parameter inventory changed after CPU audit")
    parameter_budget(*counts.values(), audit["planned_adapter_parameters"])
    provenance = {
        "model_path": plan["model"],
        "model_identity": model_identity,
        "lora_config": lora_configuration(1),
        "forward_strategy": plan["forward_strategy"],
        **counts,
        "plan": str(plan_path),
        "plan_sha256": digest(plan_path),
        "ladder_sha256": ladder_hashes,
        "input_sha256": plan["input_sha256"],
        "runtime_versions": runtime,
    }
    return (
        plan,
        rows,
        allowed,
        output,
        provenance,
        {
            "budget": budget,
            "previous_attempts": previous,
            "recipe": recipe,
            "planned_adapter_parameters": audit["planned_adapter_parameters"],
        },
    )


def execute(plan, rows, allowed, output, provenance, checks, resume=None):
    import mlx.core as mx
    from mlx.utils import tree_flatten
    from mlx_lm import load
    from mlx_lm.tuner.utils import linear_to_lora_layers

    model, tokenizer = load(plan["model"], lazy=False, trust_remote_code=False)
    model.freeze()
    mx.random.seed(plan["config"]["seed"])
    linear_to_lora_layers(model, 1, provenance["lora_config"]["lora_parameters"])
    parameters = dict(tree_flatten(model.trainable_parameters()))
    if (
        len(parameters) != 14
        or any(".layers.31." not in key for key in parameters)
        or sum(value.size for value in parameters.values())
        != checks["planned_adapter_parameters"]
        or configure_training_mode(model, True) != 31
    ):
        raise ValueError("Actual trainable topology differs from R7/audit")
    dataset = RawCompletionDataset(rows, tokenizer, allowed, 8072)
    if len(dataset) != len(rows) or dataset.dropped_long:
        raise ValueError("Pilot data cannot drop or truncate any prepared pair")
    # Tokenize every row before updating, so a stale tokenizer cannot fail midway.
    for row in rows:
        dataset.process(row)
    config = plan["config"]
    return train_pilot(
        model,
        dataset,
        provenance=provenance,
        checkpoint_dir=output / "checkpoints",
        updates=config["updates"],
        checkpoint_steps=config["checkpoint_steps"],
        accumulation=config["accumulation"],
        seed=config["seed"],
        peak_lr=config["peak_lr"],
        seconds=config["wall_seconds"],
        frozen_prefix=True,
        resume=resume,
        forward_strategy=provenance.get("forward_strategy", "full"),
        on_update=lambda value: print(json.dumps(value), flush=True),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--resume", type=Path)
    args = parser.parse_args()
    plan, rows, allowed, output, provenance, checks = prepare(
        args.plan, args.attempt, args.job
    )
    if args.resume is not None and (
        args.resume.is_absolute()
        or ".." in args.resume.parts
        or not args.resume.is_relative_to(Path(plan["output_root"]))
    ):
        raise ValueError("Resume must belong to an earlier attempt of this pilot")
    if bool(checks["previous_attempts"]) != bool(args.resume):
        raise ValueError("Retries require an explicit pinned checkpoint resume")
    output.mkdir(parents=True)
    record = {
        "job": args.job,
        "started_at": timestamp(),
        "status": "running",
        "provenance": provenance,
        "checks": checks,
        "quality_claim": False,
        "checkpoint_selected": False,
    }
    atomic_json(output / "run.json", record)
    try:
        record["progress"] = execute(
            plan, rows, allowed, output, provenance, checks, args.resume
        )
        record["status"] = "complete"
    except BaseException as error:
        record.update(
            status="failed", error_type=type(error).__name__, error=str(error)
        )
        raise
    finally:
        record["finished_at"] = timestamp()
        atomic_json(output / "run.json", record)


if __name__ == "__main__":
    main()

"""Train-only MLX LoRA runner with pinned artifacts and exact checkpoint resume."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import random
import statistics
import time
from pathlib import Path

from autopilot_state import atomic_write, now
from completion_dataset import load_completion_dataset
from completion_trainer import train_epoch
from count_model_tensors import audit, read_headers
from launch_job import active
from prepare_lora_plan import plan_modules


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verify_checkpoint(path, entry, precision):
    manifest = read(Path(path) / "download-manifest.json")
    keys = (
        ("base_model", "base_revision")
        if precision == "bf16"
        else ("repo_id", "revision")
    )
    if (manifest.get("repo_id"), manifest.get("revision")) != tuple(
        entry[k] for k in keys
    ):
        raise ValueError("Checkpoint does not match the pinned allowlist revision")
    config = read(Path(path) / "config.json")
    if precision == "bf16" and config.get("quantization"):
        raise ValueError("BF16 training requires an unquantized upstream checkpoint")
    if precision == "4bit" and config.get("quantization", {}).get("bits") != 4:
        raise ValueError("4bit fallback requires the pinned quantized checkpoint")
    return config


def canonical_headers(tensors):
    """Translate the verified HF Qwen3.5 text prefix to the MLX planning prefix."""
    result = {}
    for name, value in tensors.items():
        key = (
            name.replace("model.language_model.", "language_model.model.", 1)
            if name.startswith("model.language_model.")
            else name
        )
        if key in result:
            raise ValueError("Checkpoint tensor names collide after normalization")
        result[key] = value
    return result


def parameter_budget(llm_count, asr_count, adapter_count):
    if any(type(n) is not int or n < 0 for n in (llm_count, asr_count, adapter_count)):
        raise ValueError("Nonnegative integer parameter counts required")
    if (
        llm_count + adapter_count >= 5_000_000_000
        or llm_count + asr_count + adapter_count >= 6_000_000_000
    ):
        raise ValueError("Model plus adapter exceeds the strict parameter budget")
    return {
        "llm_plus_adapter": llm_count + adapter_count,
        "total": llm_count + asr_count + adapter_count,
    }


def real_parameter_count(path):
    """Count all unquantized artifact tensors; retain the packed MLX audit."""
    if read(Path(path) / "config.json").get("quantization"):
        return audit(path)["conservative_elements_including_auxiliary"]
    tensors, _ = read_headers(path)
    if any(
        spec["dtype"] not in {"BF16", "F16", "F32", "F64"} for spec in tensors.values()
    ):
        raise ValueError("Unquantized checkpoint contains unsupported tensor storage")
    return sum(math.prod(spec["shape"]) for spec in tensors.values())


def attach_adapters(model, plan):
    from mlx.utils import tree_flatten
    from mlx_lm.tuner.lora import LoRALinear
    from mlx_lm.tuner.utils import linear_to_lora_layers

    model.freeze()
    linear_to_lora_layers(model, plan["num_layers"], plan["lora_parameters"])
    params = tree_flatten(model.trainable_parameters())
    if not params or any(
        not name.endswith((".lora_a", ".lora_b")) for name, _ in params
    ):
        raise ValueError("Only adapter tensors may remain trainable")
    actual = sum(value.size for _, value in params)
    modules = sum(isinstance(layer, LoRALinear) for _, layer in model.named_modules())
    if actual != plan["planned_adapter_parameters"] or modules != plan["module_count"]:
        raise ValueError("Actual adapter modules/tensors differ from the audited plan")
    return {"parameters": actual, "modules": modules}


def prepare(args):
    state = read(args.state)
    if any(
        active(job) and job.get("worker_pid") != os.getpid()
        for job in state.get("running_jobs", [])
    ):
        raise RuntimeError("Another model job is active")
    g3 = read(args.g3)
    if not g3.get("passed") or not state.get("best", {}).get("g1_decided"):
        raise ValueError("Training requires G3 pass and a decided G1")
    if state["best"]["controller"] != "native":
        raise ValueError("This runner requires the audited native training renderer")
    bundle = read(args.bundle / "report.json")
    prompt_flags = {"--ask-policy-fix", "--compact-tool-spec", "--few-shot"}
    if (
        set(state["best"].get("flags", [])) & prompt_flags
        != set(bundle["flags"]) & prompt_flags
    ):
        raise ValueError("Rerender training data for the selected prompt flags first")
    if not bundle.get("passed") or bundle["max_seq_length"] != args.max_seq_length:
        raise ValueError("Training bundle/cap must match the final G3 audit")
    for path, expected in bundle["files_sha256"].items():
        if digest(path) != expected:
            raise ValueError("Training artifact hash changed")
    allowlist = read("configs/models.json")
    entry = allowlist[args.model_key]
    config = verify_checkpoint(args.model, entry, args.precision)
    asr_manifest = read(args.asr / "download-manifest.json")
    if any(
        asr_manifest.get(k) != allowlist["qwen3-asr"][k]
        for k in ("repo_id", "revision")
    ):
        raise ValueError("ASR checkpoint outside allowlist")
    tensors, _ = read_headers(args.model)
    plan = plan_modules(
        config,
        canonical_headers(tensors),
        num_layers=args.num_layers,
        rank=args.rank,
        alpha=args.alpha,
    )
    llm_count, asr_count = (
        real_parameter_count(args.model),
        real_parameter_count(args.asr),
    )
    counts = {
        "declared": parameter_budget(
            entry["base_parameter_count"],
            allowlist["qwen3-asr"]["base_parameter_count"],
            plan["planned_adapter_parameters"],
        ),
        "real_conservative": parameter_budget(
            llm_count,
            asr_count,
            plan["planned_adapter_parameters"],
        ),
    }
    files = [
        args.g3,
        args.bundle / "report.json",
        args.prepared_manifest,
        args.original_manifest,
        Path("configs/models.json"),
    ]
    files += [
        Path("scripts") / name
        for name in (
            "train_lora.py",
            "completion_trainer.py",
            "completion_loss.py",
            "completion_dataset.py",
            "training_checkpoint.py",
            "prepare_lora_plan.py",
            "count_model_tensors.py",
        )
    ]
    files += sorted(
        p
        for p in args.model.iterdir()
        if p.is_file() and p.suffix in {".json", ".safetensors", ".jinja", ".txt"}
    )
    provenance = {
        "files_sha256": {str(p): digest(p) for p in files},
        "training_files_sha256": bundle["files_sha256"],
        "model_key": args.model_key,
        "precision": args.precision,
        "controller": state["best"]["controller"],
        "flags": state["best"].get("flags", []),
        "lora": {
            k: plan[k]
            for k in (
                "num_layers",
                "lora_parameters",
                "alpha",
                "planned_adapter_parameters",
            )
        },
        "max_seq_length": args.max_seq_length,
        "gradient_checkpointing": args.gradient_checkpointing,
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("mlx", "mlx-lm", "transformers", "tokenizers")
        },
    }
    return provenance, plan, counts


def run(args):
    if args.summary.exists():
        raise ValueError("Summary already exists; do not overwrite a completed run")
    provenance, plan, counts = prepare(args)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    run_path = args.output_dir / "run.json"
    if run_path.exists():
        previous = read(run_path)
        if not args.resume or previous["provenance"] != provenance:
            raise ValueError(
                "Existing run requires identical provenance and checkpoint resume"
            )
    elif any(args.output_dir.iterdir()):
        raise ValueError("Output directory is not empty")
    record = {
        "status": "running",
        "started": now(),
        "provenance": provenance,
        "counts": counts,
        "stop_after": args.stop_after,
        "resume": str(args.resume) if args.resume else None,
    }
    atomic_write(run_path, record)
    try:
        execute_training(args, provenance, plan, counts, record, run_path)
    except Exception as error:
        record.update(
            status="failed",
            ended=now(),
            error_type=type(error).__name__,
            error=str(error)[:1000],
        )
        atomic_write(run_path, record)
        if not args.summary.exists():
            atomic_write(
                args.summary,
                {
                    "status": "failed",
                    "at": now(),
                    "platform": "mac-mlx",
                    "error_type": type(error).__name__,
                    "error": str(error)[:1000],
                    "run_json": str(run_path),
                    "model_quality_claim": False,
                },
            )
        raise


def execute_training(args, provenance, plan, counts, record, run_path):
    import mlx.core as mx
    from mlx.utils import tree_flatten
    from mlx_lm import load
    from mlx_lm.tuner.trainer import grad_checkpoint

    started = time.monotonic()
    model, tokenizer = load(str(args.model), lazy=False, trust_remote_code=False)
    if args.precision == "bf16":
        model.set_dtype(mx.bfloat16)
    adapter = attach_adapters(model, plan)
    mx.eval(model.parameters())
    if args.gradient_checkpointing:
        seen = set()
        for layer in model.layers:
            if type(layer) not in seen:
                grad_checkpoint(layer)
                seen.add(type(layer))
    load_seconds = time.monotonic() - started
    datasets = {
        part: load_completion_dataset(
            args.bundle / filename,
            tokenizer,
            args.prepared_manifest,
            args.original_manifest,
            part,
            args.max_seq_length,
        )
        for part, filename in (
            ("train", "train-ready.jsonl"),
            ("train-heldout", "train-heldout-ready.jsonl"),
        )
    }
    updates = []
    order = list(range(len(datasets["train"])))
    random.Random(args.seed).shuffle(order)
    last = time.monotonic()
    training_started = last
    metrics_path = args.output_dir / f"updates-{time.time_ns()}.jsonl"

    def on_update(value):
        nonlocal last
        current = time.monotonic()
        value = {
            **value,
            "seconds": current - last,
            "peak_memory_gib": mx.get_peak_memory() / 2**30,
        }
        last = current
        begin = (value["step"] - 1) * args.accumulation
        end = min(begin + args.accumulation, len(order))
        value["processed_tokens"] = sum(
            datasets["train"][i]["total_tokens"] for i in order[begin:end]
        )
        updates.append(value)
        with metrics_path.open("a") as handle:
            handle.write(json.dumps(value) + "\n")
        if value["step"] == 1 or value["step"] % 10 == 0:
            print(json.dumps(value), flush=True)

    progress = train_epoch(
        model,
        datasets["train"],
        datasets["train-heldout"],
        provenance=provenance,
        checkpoint_dir=args.output_dir / "checkpoints",
        seed=args.seed,
        accumulation=args.accumulation,
        peak_lr=args.learning_rate,
        checkpoint_every=100,
        patience=3,
        resume=args.resume,
        stop_after=args.stop_after,
        on_update=on_update,
    )
    elapsed = time.monotonic() - training_started
    mx.save_safetensors(
        str(args.output_dir / "adapters.safetensors"),
        dict(tree_flatten(model.trainable_parameters())),
    )
    atomic_write(
        args.output_dir / "adapter_config.json",
        {
            "fine_tune_type": "lora",
            "num_layers": plan["num_layers"],
            "lora_parameters": plan["lora_parameters"],
        },
    )
    summary = {
        "at": now(),
        "platform": "mac-mlx",
        "status": "complete",
        "model_load_seconds": load_seconds,
        "training_seconds": elapsed,
        "optimizer_steps": progress["optimizer_steps"],
        "finished_epoch_or_early_stop": progress["finished"],
        "step_seconds_median": statistics.median(v["seconds"] for v in updates)
        if updates
        else None,
        "tokens_per_second": sum(v["processed_tokens"] for v in updates) / elapsed
        if elapsed
        else None,
        "completion_tokens_per_second": sum(v["tokens"] for v in updates) / elapsed
        if elapsed
        else None,
        "peak_memory_gib": mx.get_peak_memory() / 2**30,
        "initial_update_loss": updates[0]["loss"] if updates else None,
        "last_update_loss": updates[-1]["loss"] if updates else None,
        "evaluation_history": progress["evaluation_history"],
        "estimated_epoch_seconds": elapsed
        * len(datasets["train"])
        / sum(v["microbatches"] for v in updates)
        if updates
        else None,
        "actual_adapter": adapter,
        "counts": counts,
        "run_json": str(run_path),
        "checkpoint": str(
            args.output_dir / "checkpoints" / f"step-{progress['optimizer_steps']:06d}"
        ),
        "cuda_portability": "Not established; real conversion/parity required. Quantized-base adapters require BF16 retraining before submission.",
    }
    atomic_write(args.summary, summary)
    record.update(status="complete", ended=now(), summary=str(args.summary))
    atomic_write(run_path, record)
    print(
        json.dumps(
            {
                k: summary[k]
                for k in (
                    "status",
                    "optimizer_steps",
                    "training_seconds",
                    "peak_memory_gib",
                    "estimated_epoch_seconds",
                )
            }
        ),
        flush=True,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--model-key", default="qwen3.5-4b", choices=["qwen3.5-4b"])
    p.add_argument("--precision", choices=["bf16", "4bit"], default="bf16")
    p.add_argument("--asr", type=Path, default=Path("models/qwen3-asr-0.6b-8bit"))
    p.add_argument("--bundle", type=Path, default=Path("outputs/p4-g3-bundle-01"))
    p.add_argument("--g3", type=Path, default=Path("research/lifemate/p4-g3.json"))
    p.add_argument("--state", type=Path, default=Path("outputs/autopilot-state.json"))
    p.add_argument(
        "--prepared-manifest",
        type=Path,
        default=Path("outputs/p4-training-partition-01/manifest.json"),
    )
    p.add_argument(
        "--original-manifest", type=Path, default=Path("outputs/splits.json")
    )
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--summary", type=Path, required=True)
    p.add_argument("--resume", type=Path)
    p.add_argument("--stop-after", type=int)
    p.add_argument("--num-layers", type=int, default=16)
    p.add_argument("--rank", type=int, default=16)
    p.add_argument("--alpha", type=float, default=32)
    p.add_argument("--max-seq-length", type=int, default=8072)
    p.add_argument("--accumulation", type=int, default=8)
    p.add_argument("--learning-rate", type=float, default=1e-4)
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument(
        "--gradient-checkpointing", action=argparse.BooleanOptionalAction, default=True
    )
    run(p.parse_args())


if __name__ == "__main__":
    main()

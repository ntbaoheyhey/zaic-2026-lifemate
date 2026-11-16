"""Complete-step v15 QLoRA, with exact resume and externally scored epoch gates."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import random
import shutil
import time
from pathlib import Path

from completion_dataset import RawCompletionDataset
from kaggle_inputs import verify_files
from p2_fla_runtime import configure_training_attention
from p2_train_lora_cuda import (
    completion_loss,
    digest,
    layer_device_map,
    logical_parameter_count,
    selected_modules,
)
from v15_train_core import (
    advance,
    epoch_order,
    schedule,
    validate_epoch_gate,
    validate_progress,
    validate_rows,
)
from v18_train_core import checkpoint_due

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


def verify_checkpoint(path, provenance):
    record = json.loads((path / "progress.json").read_text())
    if record["provenance"] != provenance:
        raise ValueError("Resume recipe, data, code or base model changed")
    expected = record["files_sha256"]
    for name in ("adapter_config.json", "adapter_model.safetensors", "training.pt"):
        if digest(path / name) != expected[name]:
            raise ValueError("Corrupt training checkpoint")
    return record["progress"]


def save_checkpoint(model, optimizer, scaler, output, progress, provenance):
    import torch

    name = f"checkpoint-{progress['optimizer_updates']:06d}-{progress['attempts']:06d}"
    target = output / name
    if target.exists():
        if verify_checkpoint(target, provenance) != progress:
            raise ValueError("Checkpoint boundary already exists with other state")
        return target
    temporary = output / (name + ".tmp")
    temporary.mkdir()
    model.save_pretrained(temporary, safe_serialization=True)
    torch.save(
        {
            "optimizer": optimizer.state_dict(),
            "scaler": scaler.state_dict(),
            "python_rng": random.getstate(),
            "torch_rng": torch.get_rng_state(),
            "cuda_rng": torch.cuda.get_rng_state_all(),
        },
        temporary / "training.pt",
    )
    atomic_json(
        temporary / "progress.json",
        {
            "provenance": provenance,
            "progress": progress,
            "files_sha256": {
                name: digest(temporary / name)
                for name in (
                    "adapter_config.json",
                    "adapter_model.safetensors",
                    "training.pt",
                )
            },
        },
    )
    temporary.rename(target)
    if provenance["config"].get("checkpoint_policy", {}).get("retain_all") is True:
        return target
    # Retain epoch boundaries and two latest continuation states, within this run.
    checkpoints = sorted(output.glob("checkpoint-??????-??????"))
    for old in checkpoints[:-2]:
        old_progress = json.loads((old / "progress.json").read_text())["progress"]
        if old_progress["cursor"] != 0:
            shutil.rmtree(old)
    return target


def train(args):
    invocation_started = time.monotonic()
    import torch
    from peft import LoraConfig, TaskType, get_peft_model, set_peft_model_state_dict
    from safetensors.torch import load_file
    from transformers import (
        AutoConfig,
        AutoModelForMultimodalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
    )

    manifest = verify_files(args.bundle, "research-manifest.json")
    config = json.loads((args.bundle / "config.json").read_text())
    rows = read_jsonl(args.bundle / "pairs.jsonl")
    validate_rows(rows, config)
    r2 = config.get("recipe") == "v19-R2"
    weights = [1.0] * len(rows)
    if r2:
        from v19_train_core import source_weights, training_deadline

        if args.resume:
            raise ValueError("R2 pilot is one bounded invocation; no budget reset")
        training_deadline(config, invocation_started, invocation_started, args.seconds)
        weights = source_weights(rows, config)
    if args.output.exists() or not 1 <= args.through_epoch <= config["epochs"]:
        raise ValueError("Fresh invocation output and valid epoch boundary required")
    if not 60 <= args.seconds <= 36000:
        raise ValueError(
            "Training budget must leave time for checkpoint export and panels"
        )
    if config.get("id") == "T1-pilot" and args.seconds > 10800:
        raise ValueError("T1 pilot training is capped at three hours plus setup")
    if torch.cuda.device_count() != 2 or any(
        torch.cuda.get_device_name(i) != "Tesla T4" for i in range(2)
    ):
        raise ValueError("Require the declared T4 x2 training account")
    if importlib.metadata.version("bitsandbytes") != config["bitsandbytes_version"]:
        raise ValueError("NF4 runtime changed")
    pin = json.loads((args.model / "download-manifest.json").read_text())
    if any(pin[k] != config["model"][k] for k in ("repo_id", "revision")):
        raise ValueError("Base revision changed")
    for name, sha in pin["files_sha256"].items():
        if digest(args.model / name) != sha:
            raise ValueError("Downloaded model bytes changed")
    provenance = {
        "bundle_sha256": digest(args.bundle / "research-manifest.json"),
        "base_sha256": pin["files_sha256"],
        "model": config["model"],
        "config": config,
        "versions": {k: importlib.metadata.version(k) for k in config["versions"]},
        "torch": torch.__version__,
    }
    if any(
        provenance["versions"][k].split("+")[0] != version
        for k, version in config["versions"].items()
    ):
        raise ValueError("Pinned training dependencies changed")
    progress = {"epoch": 0, "cursor": 0, "optimizer_updates": 0, "attempts": 0}
    if args.resume:
        progress = verify_checkpoint(args.resume, provenance)
    validate_progress(progress, len(rows), config["accumulation"], config["epochs"])
    if progress["epoch"] >= args.through_epoch:
        raise ValueError("Requested epoch already completed")
    if args.through_epoch > 1:
        if not args.epoch_gate:
            raise ValueError("Later epochs require the local epoch-one T100 receipt")
        gate = json.loads(args.epoch_gate.read_text())
        validate_epoch_gate(gate, config, provenance["bundle_sha256"])
    random.seed(config["seed"])
    torch.manual_seed(config["seed"])
    torch.cuda.manual_seed_all(config["seed"])
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    dataset = RawCompletionDataset(rows, tokenizer, config["allowed_sources"], 16384)
    if dataset.dropped_long or len(dataset) != len(rows):
        raise ValueError("No training target may be dropped or truncated")
    examples = [dataset.process(row) for row in dataset]
    hf_config = AutoConfig.from_pretrained(args.model, local_files_only=True)
    if (
        hf_config.model_type != "qwen3_5"
        or hf_config.text_config.num_hidden_layers != 32
    ):
        raise ValueError("Unexpected training architecture")
    loading = configure_training_attention("memory-efficient")
    model = AutoModelForMultimodalLM.from_pretrained(
        args.model,
        local_files_only=True,
        trust_remote_code=False,
        dtype=torch.float16,
        device_map=layer_device_map(32, 2),
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=False,
        ),
        **loading,
    )
    base_count = logical_parameter_count(model.parameters())
    modules = selected_modules(
        [
            name
            for name, layer in model.named_modules()
            if isinstance(layer, torch.nn.Linear)
        ],
        config["lora"]["keys"],
        32,
        config["num_layers"],
    )
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=config["lora"]["rank"],
            lora_alpha=config["lora"]["alpha"],
            lora_dropout=config["lora"]["dropout"],
            target_modules=modules,
            bias="none",
        ),
    )
    trained = {name: p for name, p in model.named_parameters() if p.requires_grad}
    adapter_count = sum(p.numel() for p in trained.values())
    if (
        base_count != config["expected_base_parameters"]
        or adapter_count != config["expected_adapter_parameters"]
        or len(modules) != config["expected_modules"]
        or any(p.dtype != torch.float32 for p in trained.values())
        or base_count + adapter_count >= 5_000_000_000
        or base_count + adapter_count + config["asr_declared_parameters"]
        >= 6_000_000_000
    ):
        raise ValueError("Actual module, precision or parameter inventory differs")
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    model.enable_input_require_grads()
    model.config.use_cache = False
    model.train()
    optimizer = torch.optim.AdamW(
        trained.values(), lr=config["learning_rate"], weight_decay=0
    )
    scaler = torch.amp.GradScaler("cuda", init_scale=config["initial_loss_scale"])
    if args.resume:
        set_peft_model_state_dict(
            model, load_file(str(args.resume / "adapter_model.safetensors"))
        )
        saved = torch.load(
            args.resume / "training.pt", map_location="cpu", weights_only=True
        )
        optimizer.load_state_dict(saved["optimizer"])
        scaler.load_state_dict(saved["scaler"])
        random.setstate(saved["python_rng"])
        torch.set_rng_state(saved["torch_rng"])
        torch.cuda.set_rng_state_all(saved["cuda_rng"])
    args.output.mkdir(parents=True)
    record = {
        "status": "running",
        "provenance": provenance,
        "base_parameters": base_count,
        "adapter_parameters": adapter_count,
        "modules": modules,
        "progress": progress,
        "quality_claim": False,
        "epoch_gate_required": config.get("recipe") not in {"v18-T1", "v19-R2"},
        "input_files": len(manifest["files_sha256"]),
    }
    atomic_json(args.output / "run.json", record)
    started = time.monotonic()
    deadline = (
        training_deadline(config, invocation_started, started, args.seconds)
        if r2
        else started + args.seconds
    )
    if time.monotonic() >= deadline:
        raise ValueError("Setup exhausted the R2 training budget")
    protected_checkpoints = bool(config.get("checkpoint_policy"))
    previous_seconds = progress.get("training_seconds", 0.0)
    if protected_checkpoints:
        progress.setdefault("training_seconds", previous_seconds)
        progress.setdefault("last_checkpoint_seconds", 0.0)
    # Exercise the actual longest sequence and every requested adapter before
    # spending an epoch. Do not step the optimizer or advance the data cursor.
    longest = max(range(len(examples)), key=lambda i: len(examples[i][0]))
    tokens, offset = examples[longest]
    tick = time.monotonic()
    with torch.autocast("cuda", dtype=torch.float16):
        smoke_loss, _ = completion_loss(
            model, torch.tensor(tokens, device="cuda:0"), offset
        )
    smoke_loss.backward()
    if any(
        p.grad is None or not torch.isfinite(p.grad).all() for p in trained.values()
    ):
        raise ValueError("Longest-sequence adapter gradient preflight failed")
    atomic_json(
        args.output / "gradient-preflight.json",
        {
            "tokens": len(tokens),
            "loss": float(smoke_loss.detach()),
            "adapter_tensors": len(trained),
            "finite_gradients": True,
            "seconds": time.monotonic() - tick,
            "peak_gib": [torch.cuda.max_memory_allocated(i) / 2**30 for i in range(2)],
        },
    )
    optimizer.zero_grad(set_to_none=True)
    del smoke_loss
    if args.resume:
        random.setstate(saved["python_rng"])
        torch.set_rng_state(saved["torch_rng"])
        torch.cuda.set_rng_state_all(saved["cuda_rng"])
    else:
        random.seed(config["seed"])
        torch.manual_seed(config["seed"])
        torch.cuda.manual_seed_all(config["seed"])
    total = (
        config["optimizer_updates"]
        if config.get("recipe") == "v18-T1"
        else math.ceil(len(examples) / config["accumulation"]) * config["epochs"]
    )
    if progress["optimizer_updates"] >= total:
        raise ValueError("The fixed training budget is already complete")
    skipped_streak = 0
    try:
        while (
            progress["epoch"] < args.through_epoch
            and progress["optimizer_updates"] < total
        ):
            if time.monotonic() >= deadline:
                break
            order = epoch_order(len(examples), config["seed"], progress["epoch"])
            begin = progress["cursor"]
            end = min(begin + config["accumulation"], len(order))
            lr = schedule(
                progress["optimizer_updates"],
                total,
                config["learning_rate"],
                config["warmup_ratio"],
            )
            for group in optimizer.param_groups:
                group["lr"] = lr
            optimizer.zero_grad(set_to_none=True)
            tick = time.monotonic()
            losses = []
            for index in order[begin:end]:
                if r2 and time.monotonic() >= deadline:
                    break
                tokens, offset = examples[index]
                with torch.autocast("cuda", dtype=torch.float16):
                    loss, _ = completion_loss(
                        model, torch.tensor(tokens, device="cuda:0"), offset
                    )
                scaler.scale(loss * weights[index] / (end - begin)).backward()
                losses.append(float(loss.detach()))
            if len(losses) != end - begin:
                optimizer.zero_grad(set_to_none=True)
                break  # Never advance a partially accumulated optimizer boundary.
            scaler.unscale_(optimizer)
            if any(p.grad is None for p in trained.values()):
                raise ValueError("A requested adapter tensor has no gradient")
            norm = torch.nn.utils.clip_grad_norm_(
                list(trained.values()), config["max_grad_norm"]
            )
            old_scale = scaler.get_scale()
            scaler.step(optimizer)
            scaler.update()
            skipped = scaler.get_scale() < old_scale
            skipped_streak = skipped_streak + 1 if skipped else 0
            progress = advance(progress, end, len(order), skipped)
            validate_progress(
                progress, len(examples), config["accumulation"], config["epochs"]
            )
            for gpu in range(2):
                torch.cuda.synchronize(gpu)
            event = {
                **progress,
                "lr": lr,
                "loss": sum(losses) / len(losses),
                "loss_scale": scaler.get_scale(),
                "grad_norm": float(norm) if torch.isfinite(norm) else None,
                "skipped": skipped,
                "seconds": time.monotonic() - tick,
                "peak_gib": [
                    torch.cuda.max_memory_allocated(i) / 2**30 for i in range(2)
                ],
            }
            with (args.output / "updates.jsonl").open("a") as f:
                f.write(json.dumps(event) + "\n")
            print(json.dumps(event), flush=True)
            if protected_checkpoints:
                progress["training_seconds"] = (
                    previous_seconds + time.monotonic() - started
                )
                save_due = checkpoint_due(config, progress, skipped=skipped)
            else:
                save_due = not skipped and (
                    progress["optimizer_updates"] % 25 == 0 or progress["cursor"] == 0
                )
            if save_due:
                if protected_checkpoints:
                    progress["last_checkpoint_seconds"] = progress["training_seconds"]
                checkpoint = save_checkpoint(
                    model, optimizer, scaler, args.output, progress, provenance
                )
                record["checkpoint"] = checkpoint.name
            record["progress"] = progress
            atomic_json(args.output / "run.json", record)
            if skipped_streak >= 8:
                raise ValueError(
                    "Eight consecutive overflows; preserve last valid state and audit"
                )
        if progress["optimizer_updates"] > 0:
            current_name = f"checkpoint-{progress['optimizer_updates']:06d}-{progress['attempts']:06d}"
            if protected_checkpoints and not (args.output / current_name).exists():
                progress["training_seconds"] = (
                    previous_seconds + time.monotonic() - started
                )
                progress["last_checkpoint_seconds"] = progress["training_seconds"]
            checkpoint = save_checkpoint(
                model, optimizer, scaler, args.output, progress, provenance
            )
            record["checkpoint"] = checkpoint.name
        record["status"] = (
            "complete"
            if config.get("recipe") == "v18-T1"
            and progress["optimizer_updates"] == total
            else "epoch-complete"
            if progress["epoch"] == args.through_epoch
            else "time-boundary"
        )
    except Exception as exc:
        record.update(
            status="failed", error_type=type(exc).__name__, error=str(exc)[:1000]
        )
        raise
    finally:
        record["progress"] = progress
        record["elapsed_seconds"] = time.monotonic() - started
        if r2:
            record["invocation_seconds"] = time.monotonic() - invocation_started
        atomic_json(args.output / "run.json", record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "model", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--epoch-gate", type=Path)
    parser.add_argument("--through-epoch", type=int, default=1)
    parser.add_argument("--seconds", type=int, default=36000)
    train(parser.parse_args())

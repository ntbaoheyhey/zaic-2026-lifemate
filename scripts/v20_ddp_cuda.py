"""Bounded two-replica fitting with the unchanged native targets and G0 gates."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import time
from datetime import timedelta
from pathlib import Path

from v20_g0_cuda import assistant_logits, module_names
from v20_train_core import cosine_lr, fit_recipe

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


def replica_batches(rows, epoch):
    """Use each source once; start with the longest rows to expose memory risk."""
    if not rows or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Require distinct nonempty sources")
    order = list(range(len(rows)))
    random.Random(2026 + epoch).shuffle(order)
    if epoch == 0:
        longest = sorted(order, key=lambda i: len(rows[i]["input_ids"]), reverse=True)[
            :2
        ]
        order = longest + [i for i in order if i not in longest]
    return [order[i : i + 2] for i in range(0, len(order), 2)]


def replica_weight(rank, count):
    """DDP averages two gradients; an odd tail keeps the single real row's loss."""
    if rank not in (0, 1) or count not in (1, 2):
        raise ValueError("Require two replicas and one or two real rows")
    return 2.0 / count if rank < count else 0.0


def train(bundle, base, output, seconds):
    import torch
    import torch.distributed as dist
    from p2_training_runtime import configure_training_attention
    from peft import LoraConfig, TaskType, get_peft_model
    from torch.nn.parallel import DistributedDataParallel
    from transformers import AutoConfig, AutoModelForCausalLM

    started = time.monotonic()
    rank = int(os.environ["LOCAL_RANK"])
    if int(os.environ["WORLD_SIZE"]) != 2 or torch.cuda.device_count() != 2:
        raise ValueError("Require exactly two local T4 replicas")
    cfg = json.loads((bundle / "config.json").read_text())
    rows = read_jsonl(bundle / "training.jsonl")
    recipe = fit_recipe(cfg, rows)
    if cfg.get("parallelism") != "ddp2" or not 0 < seconds <= cfg["hard_wall_seconds"]:
        raise ValueError("Require the registered two-replica budget")
    config = AutoConfig.from_pretrained(base, local_files_only=True)
    if config.model_type != "qwen3":
        raise ValueError("This pilot supports only the registered dense Qwen3 base")
    torch.cuda.set_device(rank)
    torch.manual_seed(2026)
    torch.cuda.manual_seed_all(2026)
    dist.init_process_group("nccl", timeout=timedelta(seconds=180))
    try:
        if rank == 0:
            output.mkdir(parents=True, exist_ok=False)
        dist.barrier()
        model = AutoModelForCausalLM.from_pretrained(
            base,
            local_files_only=True,
            dtype=torch.float16,
            device_map={"": rank},
            **configure_training_attention("memory-efficient"),
        )
        modules = module_names(
            [
                name
                for name, layer in model.named_modules()
                if isinstance(layer, torch.nn.Linear)
            ]
        )
        covered = {
            int(n.split(".layers.")[1].split(".")[0])
            for n in modules
            if ".layers." in n
        }
        if covered != set(range(config.num_hidden_layers)):
            raise ValueError("Every language layer must be covered")
        model = get_peft_model(
            model,
            LoraConfig(
                task_type=TaskType.CAUSAL_LM,
                r=64,
                lora_alpha=128,
                lora_dropout=0,
                target_modules=modules,
                bias="none",
            ),
        )
        trained = {n: p for n, p in model.named_parameters() if p.requires_grad}
        if any(
            p.dtype != torch.float32 or p.device.index != rank for p in trained.values()
        ):
            raise ValueError("Require local FP32 trainable adapters")
        model.gradient_checkpointing_enable(
            gradient_checkpointing_kwargs={"use_reentrant": False}
        )
        model.enable_input_require_grads()
        model.config.use_cache = False
        model.train()
        parallel = DistributedDataParallel(
            model,
            device_ids=[rank],
            output_device=rank,
            broadcast_buffers=False,
            gradient_as_bucket_view=True,
            find_unused_parameters=False,
        )
        optimizer = torch.optim.AdamW(trained.values(), lr=2e-4, weight_decay=0)
        scaler = torch.amp.GradScaler("cuda")
        updates = skips = attempts = 0
        history = []
        stopped = "epoch-limit"
        for epoch in range(recipe["epochs"]):
            losses = []
            for indices in replica_batches(rows, epoch):
                stop = torch.tensor(
                    int(time.monotonic() - started >= seconds - 90), device=rank
                )
                dist.all_reduce(stop, op=dist.ReduceOp.MAX)
                if stop.item():
                    stopped = "wall-budget"
                    break
                real = rank < len(indices)
                row = rows[indices[rank if real else 0]]
                lr = cosine_lr(updates, math.ceil(len(rows) / 2) * recipe["epochs"])
                for group in optimizer.param_groups:
                    group["lr"] = lr
                optimizer.zero_grad(set_to_none=True)
                with torch.autocast("cuda", dtype=torch.float16):
                    logits, targets = assistant_logits(
                        model, row, forward_model=parallel
                    )
                    raw_loss = torch.nn.functional.cross_entropy(
                        logits.float(), targets
                    )
                    loss = raw_loss * replica_weight(rank, len(indices))
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                norm = torch.nn.utils.clip_grad_norm_(list(trained.values()), 1.0)
                previous_scale = scaler.get_scale()
                scaler.step(optimizer)
                scaler.update()
                skipped = scaler.get_scale() < previous_scale
                skips += int(skipped)
                updates += int(not skipped)
                attempts += 1
                values = torch.zeros(2, device=rank)
                values[rank] = raw_loss.detach() if real else 0
                dist.all_reduce(values)
                observed = values[: len(indices)].tolist()
                losses.extend(observed)
                peak = torch.tensor(torch.cuda.max_memory_allocated(), device=rank)
                dist.all_reduce(peak, op=dist.ReduceOp.MAX)
                if rank == 0:
                    record = {
                        "epoch": epoch + 1,
                        "sources": [rows[i]["id"] for i in indices],
                        "tokens": sum(len(rows[i]["input_ids"]) for i in indices),
                        "attempt": attempts,
                        "updates": updates,
                        "skipped": skipped,
                        "loss": sum(observed) / len(observed),
                        "source_losses": observed,
                        "lr": lr,
                        "grad_norm": float(norm),
                        "scale": scaler.get_scale(),
                        "seconds": time.monotonic() - started,
                        "peak_allocated_gib": peak.item() / 1024**3,
                    }
                    with (output / "steps.jsonl").open("a") as stream:
                        stream.write(json.dumps(record) + "\n")
                del logits, targets, loss, raw_loss
            history.append(
                {
                    "epoch": epoch + 1,
                    "sources": len(losses),
                    "mean_train_loss": sum(losses) / len(losses) if losses else None,
                }
            )
            if stopped == "wall-budget":
                break
            if recipe["epoch_checkpoints"] and rank == 0:
                checkpoint = output / f"epoch-{epoch + 1:03d}"
                model.save_pretrained(checkpoint, safe_serialization=True)
                atomic_json(
                    checkpoint / "progress.json",
                    {
                        "epoch": epoch + 1,
                        "sources": len(losses),
                        "complete": len(losses) == len(rows),
                        "updates": updates,
                        "skipped_steps": skips,
                        "seconds": time.monotonic() - started,
                        "adapter_sha256": {
                            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in checkpoint.iterdir()
                            if p.is_file()
                        },
                    },
                )
            if (
                recipe["stop_loss"] is not None
                and history[-1]["mean_train_loss"] < recipe["stop_loss"]
            ):
                stopped = "loss-below-0.05"
                break
        if rank == 0:
            adapter = output / "adapter"
            model.save_pretrained(adapter, safe_serialization=True)
            atomic_json(
                output / "training.json",
                {
                    "status": stopped,
                    "epochs": history,
                    "updates": updates,
                    "skipped_steps": skips,
                    "attempts": attempts,
                    "modules": modules,
                    "parallelism": "ddp2",
                    "global_batch_size": 2,
                    "adapter_norms": {
                        n: float(p.detach().float().norm()) for n, p in trained.items()
                    },
                    "seconds": time.monotonic() - started,
                    "base_precision": "FP16",
                    "evaluation_stack": "FP16 base + unmerged FP32 LoRA",
                    "max_sequence_length": 16384,
                    "source_config": cfg,
                    "adapter_sha256": {
                        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in adapter.iterdir()
                        if p.is_file()
                    },
                },
            )
        dist.barrier()
    finally:
        dist.destroy_process_group()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--seconds", required=True, type=float)
    args = parser.parse_args()
    train(args.bundle, args.base, args.output, args.seconds)


if __name__ == "__main__":
    main()

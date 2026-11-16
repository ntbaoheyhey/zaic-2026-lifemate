"""Single-epoch completion trainer with exact optimizer-boundary resume.

Library only: real LoRA runs still require G1/G3, frozen provenance, and an idle
model slot. No model loading or GPU job is performed on import.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path

from completion_loss import exclusive_end_loss
from training_checkpoint import load_checkpoint, save_checkpoint


def learning_rate(step, total_steps, peak=1e-4):
    """Zero-based optimizer step; 5% linear warmup followed by cosine decay."""
    if total_steps < 1 or not 0 <= step < total_steps:
        raise ValueError("Step outside the one-epoch schedule")
    warmup = max(1, math.ceil(total_steps * 0.05))
    if step < warmup:
        return peak * (step + 1) / warmup
    position = (step - warmup) / max(1, total_steps - warmup - 1)
    return peak * 0.5 * (1 + math.cos(math.pi * position))


def _batch(dataset, index):
    import mlx.core as mx

    tokens, offset = dataset.process(dataset[index])
    if not 0 < offset < len(tokens):
        raise ValueError("Empty or invalid completion")
    return mx.array([tokens]), mx.array([[offset, len(tokens)]])


def evaluate_completions(model, dataset):
    """Token-weighted loss over all train-heldout examples, with dropout off."""
    import mlx.core as mx

    if not len(dataset):
        raise ValueError("Nonempty train-heldout data required")
    was_training = model.training
    model.eval()
    total_loss, total_tokens = 0.0, 0
    try:
        for index in range(len(dataset)):
            loss, count = exclusive_end_loss(model, *_batch(dataset, index))
            mx.eval(loss, count)
            total_loss += loss.item() * count.item()
            total_tokens += count.item()
    finally:
        model.train(was_training)
    result = total_loss / total_tokens
    if not math.isfinite(result):
        raise ValueError("Nonfinite heldout loss")
    return result


def train_epoch(
    model,
    train_dataset,
    heldout_dataset,
    *,
    provenance,
    checkpoint_dir,
    seed=42,
    accumulation=8,
    peak_lr=1e-4,
    checkpoint_every=100,
    patience=3,
    resume=None,
    stop_after=None,
    on_update=None,
):
    """Use batch one; average microbatch gradients and flush the final short group.

    stop_after is an absolute optimizer-step boundary for smoke/interruption.
    Checkpoints contain dropout RNG, immutable example order, optimizer moments,
    learning-rate config, eval history and cursor. No uncommitted gradients are
    checkpointed. Train and train-heldout must be disjoint by example and source;
    source_id may be omitted only for synthetic datasets in both partitions.
    Caller uses the original-train loader and pins source/model/tokenizer/data/
    runtime in provenance; ID checks alone cannot establish original membership.
    """
    import mlx.core as mx
    from mlx import nn, optimizers
    from mlx.utils import tree_map

    for value in (accumulation, checkpoint_every, patience):
        if type(value) is not int or value < 1:
            raise ValueError("Positive integer training controls required")
    if not math.isfinite(peak_lr) or peak_lr <= 0:
        raise ValueError("Positive finite learning rate required")
    if stop_after is not None and (type(stop_after) is not int or stop_after < 1):
        raise ValueError("stop_after must be a positive optimizer step")
    if not len(train_dataset) or not len(heldout_dataset):
        raise ValueError("Both training partitions must be nonempty")
    if not isinstance(provenance, dict) or not provenance:
        raise ValueError("Pinned training provenance required")
    ids, example_sets, sources = {}, {}, {}
    for name, dataset in (("train", train_dataset), ("train-heldout", heldout_dataset)):
        keys = [dataset[i].get("id") for i in range(len(dataset))]
        if any(not isinstance(key, str) or not key for key in keys):
            raise ValueError("Nonempty training example IDs required")
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate training example IDs")
        example_sets[name] = set(keys)
        ids[name] = hashlib.sha256(json.dumps(keys).encode()).hexdigest()
        sources[name] = [dataset[i].get("source_id") for i in range(len(dataset))]
    if example_sets["train"] & example_sets["train-heldout"]:
        raise ValueError("Training and train-heldout example IDs overlap")
    if any(key is not None for keys in sources.values() for key in keys):
        if any(
            not isinstance(key, str) or not key
            for keys in sources.values()
            for key in keys
        ):
            raise ValueError("Complete source IDs required for both partitions")
        if set(sources["train"]) & set(sources["train-heldout"]):
            raise ValueError("Training and train-heldout source IDs overlap")
    total_steps = math.ceil(len(train_dataset) / accumulation)
    identity = {
        "caller": provenance,
        "ordered_ids": ids,
        "ordered_source_ids": {
            name: hashlib.sha256(json.dumps(keys).encode()).hexdigest()
            for name, keys in sources.items()
        },
        "trainer": {
            "seed": seed,
            "accumulation": accumulation,
            "peak_lr": peak_lr,
            "checkpoint_every": checkpoint_every,
            "patience": patience,
            "total_steps": total_steps,
            "loss": "exclusive-end-completion",
            "epochs": 1,
        },
    }
    optimizer = optimizers.Adam(learning_rate=peak_lr)
    host_rng = random.Random(seed)
    if resume:
        progress, trees = load_checkpoint(resume, provenance=identity)
        if len(progress["example_order"]) != len(train_dataset):
            raise ValueError("Resume dataset length differs")
        steps = progress["optimizer_steps"]
        if (
            steps > total_steps
            or progress["epoch"] != 0
            or progress["cursor"] != min(steps * accumulation, len(train_dataset))
        ):
            raise ValueError("Resume cursor is not the recorded optimizer boundary")
        model.update(trees["adapter"])
        optimizer.state = trees["optimizer"]
        # MLX 0.32 exposes a runtime state container, not a mutable Python list.
        # Restore its arrays in place; rebinding mx.random.state would only
        # shadow the attribute without restoring the generator's actual state.
        for current, saved in zip(mx.random.state, trees["mlx_rng"], strict=True):
            current[:] = saved
        host_rng.setstate(trees["host_rng"])
        mx.eval(model.trainable_parameters(), optimizer.state, mx.random.state)
        if optimizer.step.item() != progress["optimizer_steps"]:
            raise ValueError("Optimizer step and cursor metadata disagree")
    else:
        mx.random.seed(seed)
        order = list(range(len(train_dataset)))
        host_rng.shuffle(order)
        progress = {
            "optimizer_steps": 0,
            "epoch": 0,
            "cursor": 0,
            "pending_microbatches": 0,
            "example_order": order,
            "best_loss": None,
            "best_step": None,
            "stale_evaluations": 0,
            "evaluation_history": [],
            "trained_tokens": 0,
            "finished": False,
        }
    if progress["finished"] or (
        stop_after and progress["optimizer_steps"] >= stop_after
    ):
        return progress
    model.train()
    loss_and_grad = nn.value_and_grad(model, exclusive_end_loss)
    while progress["cursor"] < len(train_dataset):
        cursor = progress["cursor"]
        end = min(cursor + accumulation, len(train_dataset))
        gradients = None
        losses, tokens = 0.0, 0
        for index in progress["example_order"][cursor:end]:
            (loss, count), grad = loss_and_grad(model, *_batch(train_dataset, index))
            gradients = (
                grad
                if gradients is None
                else tree_map(lambda a, b: a + b, gradients, grad)
            )
            mx.eval(gradients, loss, count, mx.random.state)
            if not math.isfinite(loss.item()):
                raise ValueError("Nonfinite training loss")
            losses += loss.item()
            tokens += count.item()
        group_size = end - cursor
        gradients = tree_map(lambda g, size=group_size: g / size, gradients)
        lr = learning_rate(progress["optimizer_steps"], total_steps, peak_lr)
        optimizer.learning_rate = lr
        optimizer.update(model, gradients)
        mx.eval(model.trainable_parameters(), optimizer.state)
        progress["cursor"] = end
        progress["optimizer_steps"] += 1
        progress["trained_tokens"] += tokens
        step = progress["optimizer_steps"]
        progress["finished"] = end == len(train_dataset)
        # A smoke/interruption saves state but does not introduce an extra eval,
        # preserving identical patience/history when the epoch resumes.
        if step % checkpoint_every == 0 or progress["finished"]:
            eval_loss = evaluate_completions(model, heldout_dataset)
            progress["evaluation_history"].append({"step": step, "loss": eval_loss})
            if progress["best_loss"] is None or eval_loss < progress["best_loss"]:
                progress.update(
                    best_loss=eval_loss, best_step=step, stale_evaluations=0
                )
            else:
                progress["stale_evaluations"] += 1
            if progress["stale_evaluations"] >= patience:
                progress["finished"] = True
        stopping = stop_after is not None and step >= stop_after
        if step % checkpoint_every == 0 or progress["finished"] or stopping:
            save_checkpoint(
                Path(checkpoint_dir) / f"step-{step:06d}",
                provenance=identity,
                progress=progress,
                trees={
                    "adapter": model.trainable_parameters(),
                    "optimizer": optimizer.state,
                    "mlx_rng": [mx.array(key) for key in mx.random.state],
                    "host_rng": host_rng.getstate(),
                },
            )
        if on_update:
            on_update(
                {
                    "step": step,
                    "microbatches": end - cursor,
                    "loss": losses / (end - cursor),
                    "tokens": tokens,
                    "lr": lr,
                }
            )
        if progress["finished"] or stopping:
            break
    return progress

"""Fixed-update R5 library; never select checkpoints by heldout loss.

The caller owns model/data/prompt/runtime gates and the bounded Mac supervisor.
This module has no CLI and cannot launch or authorize a training job by itself.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import time
from pathlib import Path

from completion_trainer import _batch, learning_rate
from r11_mlx_backward_probe import audit_update, configure_training_mode
from training_checkpoint import load_checkpoint, save_checkpoint


def train_pilot(
    model,
    dataset,
    *,
    provenance,
    checkpoint_dir,
    updates,
    checkpoint_steps,
    accumulation=1,
    seed=2026,
    peak_lr=1e-5,
    seconds=3300,
    frozen_prefix=True,
    resume=None,
    stop_after=None,
    on_update=None,
    forward_strategy="full",
):
    """Run a frozen budget with exact optimizer/RNG/cursor checkpoint resume.

    No loss evaluation, patience, best-step selection, dataset repetition, or
    automatic budget extension. A later agent evaluation chooses the checkpoint.
    Interrupted partial gradients are discarded; only complete updates are saved.
    """
    import mlx.core as mx
    from completion_loss import exclusive_end_loss
    from mlx import nn, optimizers
    from mlx.utils import tree_flatten, tree_map

    if forward_strategy not in {"full", "materialized-prefix"}:
        raise ValueError("Unknown pilot forward strategy")

    if (
        type(updates) is not int
        or type(accumulation) is not int
        or min(updates, accumulation) < 1
        or updates * accumulation > len(dataset)
        or not 0 < seconds <= 3500
        or not math.isfinite(peak_lr)
        or peak_lr <= 0
    ):
        raise ValueError("Invalid fixed pilot budget")
    boundaries = list(checkpoint_steps)
    if (
        not boundaries
        or any(type(step) is not int for step in boundaries)
        or boundaries != sorted(set(boundaries))
        or boundaries[0] < 1
        or boundaries[-1] != updates
    ):
        raise ValueError("Fixed checkpoint boundaries must include the final update")
    if stop_after is not None and (
        type(stop_after) is not int or not 1 <= stop_after <= updates
    ):
        raise ValueError("Interruption boundary outside fixed budget")
    if not isinstance(provenance, dict) or not provenance:
        raise ValueError("Pinned caller provenance required")
    ids = [dataset[i].get("id") for i in range(len(dataset))]
    sources = [dataset[i].get("source_id") for i in range(len(dataset))]
    if any(not isinstance(x, str) or not x for x in ids + sources) or len(
        set(ids)
    ) != len(ids):
        raise ValueError("Unique example IDs and complete source IDs required")
    parameters = dict(tree_flatten(model.trainable_parameters()))
    if not parameters or any(
        not name.endswith((".lora_a", ".lora_b")) for name in parameters
    ):
        raise ValueError("Only LoRA adapters may be trained")
    identity = {
        "caller": provenance,
        "dataset_ids": hashlib.sha256(json.dumps([ids, sources]).encode()).hexdigest(),
        "trainer": {
            "updates": updates,
            "checkpoint_steps": boundaries,
            "accumulation": accumulation,
            "seed": seed,
            "peak_lr": peak_lr,
            "lr_floor_ratio": 0.1,
            "seconds": seconds,
            "frozen_prefix": frozen_prefix,
            "forward_strategy": forward_strategy,
            "selection": "external train-heldout agent score only",
            "loss": "exclusive-end-completion",
        },
    }
    optimizer = optimizers.Adam(learning_rate=peak_lr)
    rng = random.Random(seed)
    if resume:
        progress, trees = load_checkpoint(resume, provenance=identity)
        step = progress["optimizer_steps"]
        if (
            len(progress["example_order"]) != len(dataset)
            or progress["epoch"] != 0
            or not 0 <= step <= updates
            or progress["cursor"] != step * accumulation
        ):
            raise ValueError("Pilot resume cursor disagrees with fixed budget")
        model.update(trees["adapter"])
        optimizer.state = trees["optimizer"]
        for current, saved in zip(mx.random.state, trees["mlx_rng"], strict=True):
            current[:] = saved
        rng.setstate(trees["host_rng"])
        mx.eval(model.trainable_parameters(), optimizer.state, mx.random.state)
        if optimizer.step.item() != step:
            raise ValueError("Optimizer step differs from saved progress")
    else:
        mx.random.seed(seed)
        order = list(range(len(dataset)))
        rng.shuffle(order)
        progress = {
            "optimizer_steps": 0,
            "epoch": 0,
            "cursor": 0,
            "pending_microbatches": 0,
            "example_order": order,
            "trained_tokens": 0,
            "finished": False,
            "elapsed_training_seconds": 0.0,
        }
    if progress["finished"] or (
        stop_after is not None and progress["optimizer_steps"] >= stop_after
    ):
        return progress
    configure_training_mode(model, frozen_prefix)
    prefix = None
    if forward_strategy == "materialized-prefix":
        from r11_materialized_prefix import MaterializedPrefixLoss

        prefix = MaterializedPrefixLoss(model)
    loss_and_grad = nn.value_and_grad(
        model, prefix.loss if prefix else exclusive_end_loss
    )
    started = time.monotonic()
    prior_elapsed = progress["elapsed_training_seconds"]
    deadline = started + seconds - prior_elapsed
    while progress["optimizer_steps"] < updates:
        cursor = progress["cursor"]
        end = cursor + accumulation
        gradients, losses, tokens = None, 0.0, 0
        for index in progress["example_order"][cursor:end]:
            if time.monotonic() >= deadline:
                raise TimeoutError("Pilot wall budget exhausted before update")
            batch, lengths = _batch(dataset, index)
            if prefix:
                prefix.prepare(batch)
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        "Pilot wall budget exhausted while preparing frozen prefix"
                    )
            (loss, count), grad = loss_and_grad(model, batch, lengths)
            gradients = (
                grad
                if gradients is None
                else tree_map(lambda a, b: a + b, gradients, grad)
            )
            mx.eval(gradients, loss, count, mx.random.state)
            if not math.isfinite(loss.item()):
                raise ValueError("Nonfinite pilot training loss")
            losses += loss.item()
            tokens += count.item()
        gradients = tree_map(lambda g: g / accumulation, gradients)
        finite = [mx.all(mx.isfinite(value)) for _, value in tree_flatten(gradients)]
        mx.eval(finite)
        if not all(value.item() for value in finite):
            raise ValueError("Nonfinite pilot gradients")
        before = dict(tree_flatten(model.parameters()))
        lr = max(
            peak_lr * 0.1,
            learning_rate(progress["optimizer_steps"], updates, peak_lr),
        )
        optimizer.learning_rate = lr
        optimizer.update(model, gradients)
        mx.eval(model.trainable_parameters(), optimizer.state)
        audited = audit_update(
            before, dict(tree_flatten(model.parameters())), parameters
        )
        if not audited["adapter_only_update"]:
            raise ValueError("Pilot update did not preserve frozen parameters")
        step = progress["optimizer_steps"] + 1
        progress.update(
            optimizer_steps=step,
            cursor=end,
            trained_tokens=progress["trained_tokens"] + tokens,
            finished=step == updates,
            elapsed_training_seconds=prior_elapsed + time.monotonic() - started,
        )
        stopping = stop_after is not None and step >= stop_after
        if step in boundaries or stopping:
            save_checkpoint(
                Path(checkpoint_dir) / f"step-{step:06d}",
                provenance=identity,
                progress=progress,
                trees={
                    "adapter": model.trainable_parameters(),
                    "optimizer": optimizer.state,
                    "mlx_rng": [mx.array(key) for key in mx.random.state],
                    "host_rng": rng.getstate(),
                },
            )
        if on_update:
            on_update(
                {
                    "step": step,
                    "loss": losses / accumulation,
                    "tokens": tokens,
                    "lr": lr,
                }
            )
        if progress["finished"] or stopping:
            break
    return progress

"""Bounded final-block CUDA pilot library; never launch or select a checkpoint."""

from __future__ import annotations

import math
import random
import time

from completion_trainer import learning_rate
from r11_cuda_probe import completion_loss


def validate_config(config):
    updates, accumulation = config["updates"], config["accumulation"]
    boundaries = config["checkpoint_steps"]
    if (
        type(updates) is not int
        or type(accumulation) is not int
        or min(updates, accumulation) < 1
        or updates * accumulation > 128
        or not boundaries
        or any(type(step) is not int for step in boundaries)
        or boundaries != sorted(set(boundaries))
        or boundaries[0] < 1
        or boundaries[-1] != updates
        or config["seed"] != 2026
        or config["peak_lr"] != 1e-5
        or not 0 < config["seconds"] <= 2400
    ):
        raise ValueError("Require a fixed, bounded CUDA pilot configuration")


def train_steps(model, trained, examples, ids, config, *, on_checkpoint, clock=None):
    """One fixed shuffled prefix; no loss selection, resume, or budget extension.

    The caller must verify the independent CUDA ladder, all source identities,
    all complete tokenized training pairs and the enclosing notebook deadline.
    Only fully completed predetermined update boundaries may be exported.
    """
    import torch

    validate_config(config)
    clock = clock or time.monotonic
    started = clock()
    deadline = started + config["seconds"]
    parameters = dict(model.named_parameters())
    actual = {key: value for key, value in parameters.items() if value.requires_grad}
    if (
        set(actual) != set(trained)
        or len(trained) != 14
        or any(
            actual[key] is not value
            or ".layers.31." not in key
            or not (".lora_A." in key or ".lora_B." in key)
            or value.dtype != torch.float32
            for key, value in trained.items()
        )
        or len(examples) != len(ids)
        or len(ids) != len(set(ids))
        or any(not isinstance(key, str) or not key for key in ids)
        or config["updates"] * config["accumulation"] > len(examples)
    ):
        raise ValueError("Pilot requires its exact final-block tensors and examples")
    # Validate every row before any optimizer update, including unsampled rows.
    for tokens, offset in examples:
        if (
            not isinstance(tokens, list)
            or any(type(token) is not int or token < 0 for token in tokens)
            or type(offset) is not int
            or not 0 < offset < len(tokens) <= 8072
        ):
            raise ValueError("Invalid complete completion mask before pilot update")
    frozen = {
        key: value._version
        for key, value in parameters.items()
        if not value.requires_grad
    }
    layers = model.get_base_model().model.language_model.layers
    if any(layer.training for layer in layers[:-1]) or not layers[-1].training:
        raise ValueError("Require frozen prefix eval and final-block train mode")
    order = list(range(len(examples)))
    random.Random(config["seed"]).shuffle(order)
    optimizer = torch.optim.Adam(trained.values(), lr=config["peak_lr"])
    progress = {
        "optimizer_steps": 0,
        "cursor": 0,
        "trained_tokens": 0,
        "sampled_ids": [],
        "finished": False,
        "updates": [],
    }

    def within_budget():
        if clock() >= deadline:
            raise TimeoutError("CUDA pilot cumulative worker budget exhausted")

    def frozen_unchanged():
        return all(
            parameters[key]._version == version and parameters[key].grad is None
            for key, version in frozen.items()
        )

    try:
        for step in range(config["updates"]):
            model.zero_grad(set_to_none=True)
            indices = order[
                step * config["accumulation"] : (step + 1) * config["accumulation"]
            ]
            losses, token_count = [], 0
            for index in indices:
                within_budget()
                tokens, offset = examples[index]
                loss = completion_loss(
                    model, torch.tensor(tokens, device=model.device), offset
                )
                if not torch.isfinite(loss).item():
                    raise ValueError("Nonfinite CUDA pilot loss")
                (loss / config["accumulation"]).backward()
                losses.append(loss.item())
                token_count += len(tokens) - offset
            within_budget()
            if (
                not all(
                    value.grad is not None and torch.isfinite(value.grad).all().item()
                    for value in trained.values()
                )
                or not frozen_unchanged()
            ):
                raise ValueError("Pilot gradients invalid or frozen parameters changed")
            gradient_l2 = math.sqrt(
                sum(
                    float(value.grad.double().square().sum())
                    for value in trained.values()
                )
            )
            if not math.isfinite(gradient_l2) or gradient_l2 <= 0:
                raise ValueError("Pilot gradient must be finite and nonzero")
            before = {key: value.detach().clone() for key, value in trained.items()}
            lr = max(
                config["peak_lr"] * 0.1,
                learning_rate(step, config["updates"], config["peak_lr"]),
            )
            for group in optimizer.param_groups:
                group["lr"] = lr
            optimizer.step()
            if (
                not frozen_unchanged()
                or not all(torch.isfinite(p).all().item() for p in trained.values())
                or not any(
                    not torch.equal(before[key], value)
                    for key, value in trained.items()
                )
            ):
                raise ValueError("Pilot update must change only finite adapter weights")
            within_budget()
            progress.update(
                optimizer_steps=step + 1,
                cursor=(step + 1) * config["accumulation"],
                trained_tokens=progress["trained_tokens"] + token_count,
                finished=step + 1 == config["updates"],
                elapsed_seconds=clock() - started,
            )
            progress["sampled_ids"].extend(ids[index] for index in indices)
            progress["updates"].append(
                {"step": step + 1, "loss": sum(losses) / len(losses), "lr": lr}
            )
            if step + 1 in config["checkpoint_steps"]:
                on_checkpoint(progress, optimizer)
        return progress
    finally:
        model.zero_grad(set_to_none=True)

"""Matched all-turn SFT and whole-current-trajectory preference contracts."""

from __future__ import annotations

import math

from v20_train_core import render_trajectory


def render_pair(pair, tokenizer):
    """Preserve native observations; prefer only actions generated after the user."""
    first = pair["first_current_message"]
    if not (
        pair.get("canonicalized") is True
        and pair.get("negative_full_state_matches") is False
        and pair["chosen"][:first] == pair["rejected"][:first]
        and first > 0
        and pair["chosen"][first - 1]["role"] == "user"
    ):
        raise ValueError("Require the verified pair's identical complete prompt")
    result = {k: pair[k] for k in ("id", "parent_id", "first_current_message")}
    for side in ("chosen", "rejected"):
        row = render_trajectory(pair[side], pair["tools"], tokenizer)
        current = {
            i
            for span in row["spans"]
            if span["message_index"] >= first
            for i in range(span["start"], span["end"])
        }
        row["current_mask"] = [
            i in current for i, label in enumerate(row["labels"]) if label != -100
        ]
        if not any(row["current_mask"]):
            raise ValueError("Every trajectory needs current assistant targets")
        result[side] = row
    # The existing provenance format also records a top-level sequence length.
    result["input_ids"] = max(
        (result[s]["input_ids"] for s in ("chosen", "rejected")), key=len
    )
    return result


def recipe(config, rows):
    fixed = {
        "initiative": "I17",
        "authorization": "USER PRE-APPROVED v20.6",
        "epochs": 1,
        "learning_rate": 2e-5,
        "gradient_accumulation": 4,
        "warmup_ratio": 0.05,
        "grad_clip": 1.0,
        "rank": 64,
        "supervision": "all",
        "parallelism": "single",
        "compact_json": False,
        "lora_input_autocast": True,
        "hard_wall_seconds": 7200,
        "preference_beta": 2.0,
        "preference_margin": 1.0,
    }
    if any(config.get(k) != v for k, v in fixed.items()):
        raise ValueError("Registered matched preference recipe changed")
    arm = config.get("fit_arm")
    if arm not in {"I17-P", "I17-S"} or config.get("preference_weight") != (
        0.1 if arm == "I17-P" else 0.0
    ):
        raise ValueError("Only the registered preference weight may differ")
    ids = [r["id"] for r in rows]
    parents = {r["parent_id"] for r in rows}
    if (
        len(ids) != 88
        or len(set(ids)) != 88
        or ids != config["source_ids"]
        or len(parents) != 45
        or parents & set(config["excluded_ancestry"])
        or len(config.get("data_verdict_sha256", "")) != 64
        or not config.get("warm_start_spec")
    ):
        raise ValueError(
            "Pair coverage, clean ancestry or retained initialization changed"
        )
    if config["controller"]["timeout"] != 30:
        raise ValueError("Keep the fixed watchdog")
    return {"epochs": 1, "schedule_total_updates": 22, "stop_loss": None}


def row_losses(model, row):
    import torch
    from v20_g0_cuda import assistant_logits

    logits, targets = assistant_logits(model, row)
    nll = torch.nn.functional.cross_entropy(logits.float(), targets, reduction="none")
    mask = torch.tensor(row["current_mask"], dtype=torch.bool, device=nll.device)
    if mask.shape != nll.shape or not mask.any():
        raise ValueError("Current mask differs from selected assistant labels")
    return nll.mean(), -nll[mask].mean()


def pair_backward(forward, pair, backward, *, preference_weight, scale=1.0):
    """Exact chain rule with only one differentiable trajectory graph in memory.

    The frozen-model scoring and recomputation require deterministic forwards:
    no dropout, optimizer step or RNG-dependent layer between these calls.
    ``backward`` can include dynamic loss scaling. Both arms retain all-turn SFT.
    """
    import torch

    if preference_weight not in (0.0, 0.1) or not math.isfinite(scale) or scale <= 0:
        raise ValueError("Invalid registered objective weight or batch divisor")
    coefficient = 0.0
    preference_loss = margin = 0.0
    if preference_weight:
        with torch.no_grad():
            _, chosen = forward(pair["chosen"])
            _, rejected = forward(pair["rejected"])
            logit = 2.0 * (chosen - rejected) - 1.0
            preference_loss = float(torch.nn.functional.softplus(-logit))
            margin = float(chosen - rejected)
            coefficient = preference_weight * 2.0 * torch.sigmoid(-logit)
    sft, chosen = forward(pair["chosen"])
    sft_value = float(sft.detach())
    backward((sft - coefficient * chosen) * scale)
    del sft, chosen
    if preference_weight:
        _, rejected = forward(pair["rejected"])
        backward(coefficient * rejected * scale)
        del rejected
    return {
        "loss": sft_value + preference_weight * preference_loss,
        "sft_loss": sft_value,
        "preference_loss": preference_loss,
        "margin": margin,
    }


def train_pairs(model, optimizer, scaler, trained, config, rows, output, seconds):
    import json
    import random
    import time

    import torch
    from peft.helpers import disable_input_dtype_casting
    from v20_train_core import cosine_lr
    from v2010_stable import sha

    from lifemate.run_io import atomic_json

    schedule = recipe(config, rows)
    if (
        any(
            isinstance(module, torch.nn.Dropout) and module.p != 0
            for module in model.modules()
        )
        or getattr(model.config, "attention_dropout", 0) != 0
    ):
        raise ValueError(
            "Sequential preference gradients require dropout-free forwards"
        )
    started = time.monotonic()
    order = list(range(len(rows)))
    random.Random(2026).shuffle(order)
    updates = skips = seen = 0
    stop = "epoch-complete"
    for start in range(0, len(order), 4):
        if time.monotonic() - started >= seconds - 150:
            stop = "wall-budget"
            break
        group = order[start : start + 4]
        lr = cosine_lr(
            updates, schedule["schedule_total_updates"], peak=2e-5, warmup_ratio=0.05
        )
        for pg in optimizer.param_groups:
            pg["lr"] = lr
        optimizer.zero_grad(set_to_none=True)
        records = []
        for index in group:
            pair = rows[index]

            def forward(row):
                with torch.autocast("cuda", dtype=torch.float16):
                    return row_losses(model, row)

            with disable_input_dtype_casting(model, active=True):
                metrics = pair_backward(
                    forward,
                    pair,
                    lambda loss: scaler.scale(loss).backward(),
                    preference_weight=config["preference_weight"],
                    scale=1 / len(group),
                )
            records.append(
                {"source": pair["id"], "parent_id": pair["parent_id"], **metrics}
            )
        scaler.unscale_(optimizer)
        norm = torch.nn.utils.clip_grad_norm_(list(trained.values()), 1.0)
        old_scale = scaler.get_scale()
        scaler.step(optimizer)
        scaler.update()
        skipped = scaler.get_scale() < old_scale
        updates += int(not skipped)
        skips += int(skipped)
        seen += len(group)
        with (output / "steps.jsonl").open("a") as stream:
            for record in records:
                record.update(
                    updates=updates,
                    skipped=skipped,
                    lr=lr,
                    grad_norm=float(norm),
                    scale=scaler.get_scale(),
                    seconds=time.monotonic() - started,
                )
                stream.write(json.dumps(record) + "\n")
        if not all(math.isfinite(r["loss"]) for r in records):
            stop = "nonfinite-loss"
            break
    optimizer.zero_grad(set_to_none=True)
    model.save_pretrained(output / "adapter", safe_serialization=True)
    report = {
        "initiative": "I17",
        "arm": config["fit_arm"],
        "status": stop,
        "complete": seen == len(rows) and stop == "epoch-complete",
        "epoch": 1,
        "sources": seen,
        "updates": updates,
        "skipped_steps": skips,
        "seconds": time.monotonic() - started,
        "source_config": config,
        "adapter_sha256": {
            p.name: sha(p) for p in (output / "adapter").iterdir() if p.is_file()
        },
        "positive_supervision": "all-assistant-turns",
        "preference_supervision": "current-trajectory-only",
        "g1_pass": False,
        "g3_eligible": False,
    }
    atomic_json(output / "training.json", report)
    return report

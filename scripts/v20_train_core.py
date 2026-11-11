"""Whole-trajectory assistant supervision and the fixed v20 gate contracts."""

from __future__ import annotations

import hashlib
import math

from lifemate.prompt_render import render_chat


def ranked_sources(ids, excluded, count=100, seed="v20-g0"):
    eligible = set(ids) - set(excluded)
    if len(eligible) < count:
        raise ValueError("Insufficient clean sources")
    return sorted(
        eligible, key=lambda sid: hashlib.sha256(f"{seed}:{sid}".encode()).hexdigest()
    )[:count]


def render_trajectory(messages, tools, tokenizer, context_limit=16384):
    """Use inference prefixes to label every complete assistant turn, including EOS.

    User/system/observation tokens and generation-prompt scaffolding have no loss.
    Historical assistant turns are supervised too. No sequence is truncated.
    """
    text = render_chat(tokenizer, messages, tools=tools, add_generation_prompt=False)
    tokens = tokenizer.encode(text, add_special_tokens=False)
    if not tokens or len(tokens) > context_limit:
        raise ValueError("Whole trajectory exceeds context; never truncate or drop")
    eos = tokenizer.convert_tokens_to_ids("<|im_end|>")
    if not isinstance(eos, int) or tokenizer.decode([eos]) != "<|im_end|>":
        raise ValueError("Native assistant end token is unavailable")
    spans = []
    labels = [-100] * len(tokens)
    last_user = max(i for i, m in enumerate(messages) if m["role"] == "user")
    header = tokenizer.encode("<|im_start|>assistant\n", add_special_tokens=False)
    starts = [
        i + len(header)
        for i in range(len(tokens))
        if tokens[i : i + len(header)] == header
    ]
    assistant_indices = [i for i, m in enumerate(messages) if m["role"] == "assistant"]
    if len(starts) != len(assistant_indices):
        raise ValueError("Ambiguous assistant boundaries in native serialization")
    serialized_start = dict(zip(assistant_indices, starts, strict=True))
    for index, message in enumerate(messages):
        if message["role"] != "assistant":
            continue
        if index < last_user:
            # Qwen removes empty reasoning scaffolding from history when a later
            # user query exists. Supervise the history exactly as inference sees it.
            start = serialized_start[index]
            end = tokens.index(eos, start) + 1
            labels[start:end] = tokens[start:end]
            spans.append({"message_index": index, "start": start, "end": end})
            continue
        prefix = render_chat(tokenizer, messages[:index], tools=tools)
        complete = render_chat(
            tokenizer,
            messages[: index + 1],
            tools=tools,
            add_generation_prompt=False,
        )
        before = tokenizer.encode(prefix, add_special_tokens=False)
        after = tokenizer.encode(complete, add_special_tokens=False)
        start = len(before)
        if (
            not complete.startswith(prefix)
            or after[:start] != before
            or tokens[: len(after)] != after
        ):
            raise ValueError("Full-trajectory serialization differs from inference")
        ends = [i for i in range(start, len(after)) if after[i] == eos]
        if len(ends) != 1:
            raise ValueError("Assistant target must contain exactly one end token")
        end = ends[0] + 1
        if start < 1 or end <= start or any(x != -100 for x in labels[start:end]):
            raise ValueError("Invalid or overlapping assistant loss spans")
        labels[start:end] = tokens[start:end]
        spans.append({"message_index": index, "start": start, "end": end})
    if not spans:
        raise ValueError("No assistant supervision")
    return {"text": text, "input_ids": tokens, "labels": labels, "spans": spans}


def cosine_lr(update, total, peak=2e-4, warmup_ratio=0.03):
    if total < 1 or update < 0:
        raise ValueError("Invalid optimizer schedule")
    warmup = max(1, math.ceil(total * warmup_ratio))
    if update < warmup:
        return peak * (update + 1) / warmup
    phase = min(1.0, (update - warmup) / max(1, total - warmup))
    return peak * (1 + math.cos(math.pi * phase)) / 2


def validate_completed_r2(record, config):
    """V20 reopens the completed original R2; finite-scale skips are descriptive."""
    from v19_train_core import validate_config

    validate_config(config)
    p = record.get("progress", {})
    updates, attempts = p.get("optimizer_updates"), p.get("attempts")
    if (
        record.get("provenance", {}).get("config") != config
        or record.get("status") != "epoch-complete"
        or p.get("epoch") != 1
        or p.get("cursor") != 0
        or updates != config["optimizer_updates"]
        or type(attempts) is not int
        or attempts < updates
    ):
        raise ValueError("R2 final epoch is incomplete or has inconsistent provenance")
    return {"successful_updates": updates, "skipped_updates": attempts - updates}


def g0_verdict(exact_percent, rollout_score):
    return exact_percent >= 95 and rollout_score >= 85


def fit_recipe(config, rows):
    """Keep G0 unchanged; admit full G1 coverage only after its existing gates."""
    if config.get("variant") in {"G0-A", "G0-B"}:
        if len(rows) != 100:
            raise ValueError("G0 requires its fixed 100 sources")
        return {"epochs": 15, "stop_loss": 0.05, "epoch_checkpoints": False}
    if config.get("variant") != "G1":
        raise ValueError("Unknown fit stage")
    pilot = config["pilot_verdict"]
    teacher = pilot["teacher_forced"]
    rollout = pilot["panels"]["train100"]
    if (
        pilot["status"] != "PASS"
        or teacher["complete_sources"] is not True
        or rollout["complete"] is not True
        or not g0_verdict(teacher["exact_action_percent"], rollout["score"])
        or not all(
            math.isfinite(value) and 0 <= value <= 100
            for value in (teacher["exact_action_percent"], rollout["score"])
        )
    ):
        raise ValueError("G1 requires a complete fixed G0 pass")
    epochs = config["epochs"]
    projected = config["projected_train_seconds"]
    cap = config["hard_wall_seconds"]
    if (
        type(epochs) is not int
        or epochs not in (2, 3)
        or not math.isfinite(projected)
        or not 0 < projected <= 11 * 3600
        or not 0 < cap <= 12 * 3600
        or projected > cap
    ):
        raise ValueError("G1 epochs or measured throughput exceed the fixed budget")
    expected = config["source_ids"]
    ids = [row["id"] for row in rows]
    if not expected or len(ids) != len(set(ids)) or sorted(ids) != sorted(expected):
        raise ValueError("G1 must retain every source from its frozen manifest")
    excluded = set(config["excluded_ancestry"])
    if any(row["id"] in excluded or row.get("parent_id") in excluded for row in rows):
        raise ValueError("G1 held-out ancestry entered training")
    return {"epochs": epochs, "stop_loss": None, "epoch_checkpoints": True}

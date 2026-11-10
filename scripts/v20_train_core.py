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

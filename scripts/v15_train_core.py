"""Pure training contracts for complete v15 data and resumable epoch boundaries."""

from __future__ import annotations

import math
import random


def validate_config(config):
    if config.get("recipe") == "v19-R2":
        from v19_train_core import validate_config as validate_r2

        validate_r2(config)
        return
    if config.get("recipe") == "v18-T1":
        from v18_train_core import validate_config as validate_t1

        validate_t1(config)
        return
    if (
        config["epochs"] != 3
        or config["max_seq_length"] != 16384
        or config["num_layers"] != 32
        or config["expected_modules"] != 248
        or config["expected_adapter_parameters"] != 129859584
        or config["lora"]["rank"] != 64
        or config["lora"]["alpha"] != 128
        or config["base_quantization"] != "nf4"
        or config["bitsandbytes_version"] != "0.50.2"
        or config["cuda_placement"] != "two-gpu-layer-split"
        or config["retrieval"] not in {"mmr_quota", "none"}
        or config["accumulation"] != 8
        or config["learning_rate"] != 2e-4
        or config["warmup_ratio"] != 0.03
        or config["seed"] != 2026
        or config["expected_pairs"] != 2850
    ):
        raise ValueError("Configuration differs from the v15 recipe check")
    allowed, excluded = config["allowed_sources"], config["heldout_sources"]
    if (
        len(allowed) != 931
        or len(set(allowed)) != len(allowed)
        or len(excluded) != 150
        or len(set(excluded)) != len(excluded)
        or set(allowed) & set(excluded)
    ):
        raise ValueError("Original-train eligibility or frozen H150 changed")


def validate_rows(rows, config):
    if config.get("recipe") == "v19-R2":
        from v19_train_core import validate_rows as validate_r2_rows

        validate_r2_rows(rows, config)
        return
    validate_config(config)
    if len(rows) != config["expected_pairs"]:
        raise ValueError("Incomplete assistant-step census")
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate assistant target")
    if {r["source_id"] for r in rows} != set(config["allowed_sources"]):
        raise ValueError("Missing source or heldout contamination")
    for row in rows:
        if set(row) & {"label", "final_state"}:
            raise ValueError("Unexpected evaluation supervision")
        if (
            not 0 < row["prompt_tokens"] < row["total_tokens"] <= 16384
            or row["prompt_tokens"] + row["completion_tokens"] != row["total_tokens"]
            or row["prompt_tokens"] + 256 > 16384
            or not 0 < row["completion_tokens"] <= 256
            or not row["completion"].endswith("<|im_end|>")
            or row["input_mode"]
            not in ({"gold", "asr"} if config.get("recipe") == "v18-T1" else {"gold"})
        ):
            raise ValueError("Invalid complete response-only sequence")


def epoch_order(size, seed, epoch):
    if size < 1 or epoch < 0:
        raise ValueError("Invalid epoch dimensions")
    order = list(range(size))
    random.Random(seed + epoch).shuffle(order)
    return order


def schedule(step, total, peak, warmup_ratio):
    if not 0 <= step < total or not 0 < warmup_ratio < 1 or peak <= 0:
        raise ValueError("Invalid global optimizer schedule")
    warmup = max(1, math.ceil(total * warmup_ratio))
    if step < warmup:
        return peak * (step + 1) / warmup
    return (
        peak
        * 0.5
        * (1 + math.cos(math.pi * (step - warmup) / max(1, total - warmup - 1)))
    )


def validate_progress(progress, size, accumulation, epochs):
    per_epoch = math.ceil(size / accumulation)
    epoch, cursor = progress["epoch"], progress["cursor"]
    if not 0 <= epoch <= epochs or not 0 <= cursor < size:
        raise ValueError("Invalid epoch or cursor")
    if cursor % accumulation or (epoch == epochs and cursor != 0):
        raise ValueError("Resume must be at a successful optimizer boundary")
    if progress["optimizer_updates"] != epoch * per_epoch + cursor // accumulation:
        raise ValueError("Optimizer/data cursor disagreement")
    if progress["attempts"] < progress["optimizer_updates"]:
        raise ValueError("Impossible optimizer attempt count")


def advance(progress, end, size, skipped):
    result = {**progress, "attempts": progress["attempts"] + 1}
    if skipped:
        return result
    result["optimizer_updates"] += 1
    result["cursor"] = end
    if end == size:
        result["epoch"] += 1
        result["cursor"] = 0
    return result


def validate_epoch_gate(gate, config, bundle_sha256):
    score = gate.get("score")
    if (
        gate.get("bundle_sha256") != bundle_sha256
        or gate.get("train_id") != config["id"]
        or gate.get("epoch") != 1
        or gate.get("panel") != "T100"
        or isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not math.isfinite(score)
        or score <= 50.24
        or any(
            not isinstance(gate.get(key), str)
            or len(gate[key]) != 64
            or any(c not in "0123456789abcdef" for c in gate[key])
            for key in ("prediction_sha256", "epoch_checkpoint_sha256")
        )
    ):
        raise ValueError("Epoch-one fit gate failed")

"""Runtime corrections for the Phase 2 CUDA fine-tuning recovery."""

import math


def evaluation_due(progress, skipped):
    """Evaluate successful updates every 50 steps and at the epoch boundary."""
    return not skipped and (
        progress["finished"]
        or (
            progress["optimizer_updates"] > 0
            and progress["optimizer_updates"] % 50 == 0
        )
    )


def validated_initial_scale(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("Loss scale must be numeric")
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Loss scale must be finite and positive")
    return float(value)


def advance_progress(progress, begin, end, total, skipped):
    """An overflow must not discard examples that never updated the adapter."""
    return {
        **progress,
        "step": progress["step"] + 1,
        "optimizer_updates": progress["optimizer_updates"] + int(not skipped),
        "cursor": begin if skipped else end,
        "finished": not skipped and end == total,
    }


def efficient_attention(
    module,
    query,
    key,
    value,
    attention_mask,
    dropout=0.0,
    scaling=None,
    is_causal=None,
    **kwargs,
):
    import torch
    from torch.nn.attention import SDPBackend, sdpa_kernel

    if kwargs.get("output_attentions", False):
        raise ValueError("Efficient SDPA does not return attention matrices")
    groups = getattr(module, "num_key_value_groups", 1)
    if groups > 1:
        key = key.repeat_interleave(groups, dim=1)
        value = value.repeat_interleave(groups, dim=1)
    causal = getattr(module, "is_causal", True) if is_causal is None else is_causal
    causal = bool(query.shape[2] > 1 and attention_mask is None and causal)
    with sdpa_kernel(SDPBackend.EFFICIENT_ATTENTION):
        output = torch.nn.functional.scaled_dot_product_attention(
            query,
            key,
            value,
            attn_mask=attention_mask,
            dropout_p=dropout,
            scale=scaling,
            is_causal=causal,
            enable_gqa=False,
        )
    return output.transpose(1, 2).contiguous(), None


def configure_training_attention(name):
    if name == "auto":
        return {}
    if name != "memory-efficient":
        raise ValueError("Unknown training attention implementation")
    from transformers import AttentionInterface
    from transformers.masking_utils import (
        ALL_MASK_ATTENTION_FUNCTIONS,
        AttentionMaskInterface,
    )

    key = "lifemate_p2_training_efficient_sdpa"
    AttentionInterface.register(key, efficient_attention)
    AttentionMaskInterface.register(key, ALL_MASK_ATTENTION_FUNCTIONS["sdpa"])
    return {"attn_implementation": key}

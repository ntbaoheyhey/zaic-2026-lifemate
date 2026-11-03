"""Opt-in CUDA SDPA without GQA's quadratic math fallback on Turing."""

ATTENTION_NAME = "lifemate_memory_efficient_sdpa"


def memory_efficient_sdpa(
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
        raise ValueError("Memory-efficient SDPA cannot return attention matrices")
    groups = getattr(module, "num_key_value_groups", 1)
    if groups > 1:
        # T4 cannot use FlashAttention; enable_gqa=True selects the large math
        # fallback. Explicitly expand only K/V, then require the efficient kernel.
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


def configure_attention(name):
    if name == "auto":
        return {}
    if name != "memory-efficient":
        raise ValueError("Unknown CUDA attention implementation")
    from transformers import AttentionInterface
    from transformers.masking_utils import (
        ALL_MASK_ATTENTION_FUNCTIONS,
        AttentionMaskInterface,
    )

    AttentionInterface.register(ATTENTION_NAME, memory_efficient_sdpa)
    AttentionMaskInterface.register(
        ATTENTION_NAME, ALL_MASK_ATTENTION_FUNCTIONS["sdpa"]
    )
    return {"attn_implementation": ATTENTION_NAME}

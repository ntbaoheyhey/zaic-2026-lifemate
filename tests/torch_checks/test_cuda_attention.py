import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

import torch
from torch.nn.attention import SDPBackend

from lifemate.cuda_attention import (
    ATTENTION_NAME,
    configure_attention,
    memory_efficient_sdpa,
)


class CudaAttentionTests(unittest.TestCase):
    def test_expanded_gqa_matches_math_reference_for_prefill_decode_and_mask(self):
        torch.manual_seed(7)
        module = SimpleNamespace(num_key_value_groups=2, is_causal=True)
        for query_length, masked in [(5, False), (1, False), (5, True)]:
            query = torch.randn(1, 4, query_length, 8)
            key, value = torch.randn(1, 2, 5, 8), torch.randn(1, 2, 5, 8)
            mask = (
                torch.ones(query_length, 5, dtype=torch.bool).tril() if masked else None
            )
            expected = torch.nn.functional.scaled_dot_product_attention(
                query,
                key,
                value,
                attn_mask=mask,
                is_causal=query_length > 1 and mask is None,
                enable_gqa=True,
            ).transpose(1, 2)
            with patch(
                "torch.nn.attention.sdpa_kernel", return_value=nullcontext()
            ) as kernel:
                actual, weights = memory_efficient_sdpa(module, query, key, value, mask)
            kernel.assert_called_once_with(SDPBackend.EFFICIENT_ATTENTION)
            torch.testing.assert_close(actual, expected)
            self.assertIsNone(weights)

    def test_custom_attention_retains_sdpa_mask_registration(self):
        from transformers import AttentionInterface
        from transformers.masking_utils import ALL_MASK_ATTENTION_FUNCTIONS

        self.assertEqual(configure_attention("auto"), {})
        with self.assertRaises(ValueError):
            configure_attention("unknown")
        self.assertEqual(
            configure_attention("memory-efficient"),
            {"attn_implementation": ATTENTION_NAME},
        )
        self.assertIs(AttentionInterface()[ATTENTION_NAME], memory_efficient_sdpa)
        self.assertIs(
            ALL_MASK_ATTENTION_FUNCTIONS[ATTENTION_NAME],
            ALL_MASK_ATTENTION_FUNCTIONS["sdpa"],
        )

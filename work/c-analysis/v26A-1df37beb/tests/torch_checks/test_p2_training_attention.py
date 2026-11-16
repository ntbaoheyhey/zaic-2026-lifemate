"""CPU algebra/gradient parity; the Kaggle smoke checks the real CUDA kernel."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import torch
from torch.nn.attention import SDPBackend, sdpa_kernel

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from p2_training_runtime import efficient_attention


class AttentionParityTests(unittest.TestCase):
    def test_gqa_output_and_gradients_match_reference(self):
        for length, masked in [(5, False), (5, True), (1, False)]:
            with self.subTest(length=length, masked=masked):
                torch.manual_seed(2026)
                tensors = [
                    torch.randn(1, heads, length, 8, requires_grad=True)
                    for heads in (4, 2, 2)
                ]
                reference = [x.detach().clone().requires_grad_() for x in tensors]
                mask = None
                if masked:
                    mask = torch.ones(length, length, dtype=torch.bool).tril()
                module = SimpleNamespace(num_key_value_groups=2, is_causal=True)
                with patch(
                    "torch.nn.attention.sdpa_kernel",
                    side_effect=lambda *_: sdpa_kernel(SDPBackend.MATH),
                ):
                    actual, weights = efficient_attention(
                        module,
                        *tensors,
                        mask,
                        scaling=0.2,
                    )
                with sdpa_kernel(SDPBackend.MATH):
                    expected = torch.nn.functional.scaled_dot_product_attention(
                        *reference,
                        attn_mask=mask,
                        scale=0.2,
                        is_causal=length > 1 and mask is None,
                        enable_gqa=True,
                    ).transpose(1, 2)
                self.assertIsNone(weights)
                torch.testing.assert_close(actual, expected, rtol=1e-5, atol=1e-6)
                actual.square().sum().backward()
                expected.square().sum().backward()
                for a, b in zip(tensors, reference, strict=True):
                    torch.testing.assert_close(a.grad, b.grad, rtol=1e-5, atol=1e-6)


if __name__ == "__main__":
    unittest.main()

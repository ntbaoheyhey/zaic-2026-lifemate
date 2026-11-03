"""Compare native 1D RoPE against the published Qwen-ASR three-axis formula.

Reference: Qwen-ASR 0.0.6, get_rope_index and
Qwen3ASRThinkerTextRotaryEmbedding (Apache-2.0). No weights/model inference.
"""

import unittest

import torch
from transformers import Qwen3Config
from transformers.models.qwen3.modeling_qwen3 import Qwen3RotaryEmbedding


class ASRRotaryParityTests(unittest.TestCase):
    def test_repeated_audio_positions_match_native_prefill_and_decode(self):
        config = Qwen3Config(
            head_dim=128,
            hidden_size=1024,
            num_attention_heads=16,
            rope_theta=1_000_000,
            rope_parameters={"rope_type": "default", "rope_theta": 1_000_000},
        )
        native = Qwen3RotaryEmbedding(config)
        # Audio get_rope_index derives one cumsum position sequence and repeats
        # it across all axes, including padding and subsequent decode offsets.
        for offset, length in ((0, 13), (0, 8072), (8072, 1), (32767, 1)):
            positions = torch.arange(offset, offset + length).unsqueeze(0)
            repeated = positions.unsqueeze(0).expand(3, -1, -1)
            inv_freq = 1.0 / (1_000_000 ** (torch.arange(0, 128, 2).float() / 128))
            freqs = (
                inv_freq[None, None, :, None].expand(3, 1, -1, 1)
                @ repeated[:, :, None, :].float()
            ).transpose(2, 3)
            interleaved = freqs[0].clone()
            for axis, shift in ((1, 1), (2, 2)):
                selected = slice(shift, 20 * 3, 3)
                interleaved[..., selected] = freqs[axis, ..., selected]
            embedding = torch.cat((interleaved, interleaved), dim=-1)
            actual_cos, actual_sin = native(torch.empty(1, length, 128), positions)
            with self.subTest(offset=offset, length=length):
                torch.testing.assert_close(actual_cos, embedding.cos(), atol=0, rtol=0)
                torch.testing.assert_close(actual_sin, embedding.sin(), atol=0, rtol=0)


if __name__ == "__main__":
    unittest.main()

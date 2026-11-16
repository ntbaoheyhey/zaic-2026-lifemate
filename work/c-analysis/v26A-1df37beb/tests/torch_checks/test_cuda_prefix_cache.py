"""Exercise real hybrid cache mutation and generate() slicing on a tiny CPU model."""

import sys
import time
import unittest
from pathlib import Path

import torch
from transformers import (
    Qwen3_5Config,
    Qwen3_5ForConditionalGeneration,
    Qwen3_5TextConfig,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from lifemate.cuda_cache import CudaPrefixCache


class HybridPrefixCacheTests(unittest.TestCase):
    def test_reused_hybrid_cache_matches_fresh_prefill_and_generation(self):
        torch.set_num_threads(1)
        torch.manual_seed(2026)
        config = Qwen3_5TextConfig(
            vocab_size=32,
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=2,
            num_attention_heads=2,
            num_key_value_heads=1,
            head_dim=16,
            linear_num_key_heads=1,
            linear_num_value_heads=2,
            linear_key_head_dim=8,
            linear_value_head_dim=8,
            layer_types=["linear_attention", "full_attention"],
            pad_token_id=0,
            eos_token_id=31,
        )
        model = Qwen3_5ForConditionalGeneration(
            Qwen3_5Config(
                text_config=config.to_dict(),
                vision_config={
                    "depth": 1,
                    "hidden_size": 32,
                    "num_heads": 2,
                    "intermediate_size": 64,
                    "out_hidden_size": 32,
                },
            )
        ).eval()
        cache = CudaPrefixCache(chunk_size=8)
        first = torch.tensor([[1, 2, 3, 4] * 5])
        second = torch.cat([first[:, :16], torch.tensor([[5, 6, 7, 8] * 3])], dim=1)
        with torch.inference_mode():
            working, _ = cache.prepare(
                model, first, first[0, :16].tolist(), time.monotonic() + 30
            )
            model.generate(
                first, past_key_values=working, max_new_tokens=2, do_sample=False
            )
            self.assertEqual(cache.cache.get_seq_length(), 16)
            working, reused = cache.prepare(
                model, second, second[0, :24].tolist(), time.monotonic() + 30
            )
            self.assertEqual(reused, 16)
            cached = model.generate(
                second, past_key_values=working, max_new_tokens=3, do_sample=False
            )
            fresh_cache = CudaPrefixCache(chunk_size=8)
            fresh, reused = fresh_cache.prepare(
                model, second, second[0, :24].tolist(), time.monotonic() + 30
            )
            self.assertEqual(reused, 0)
            reference = model.generate(
                second, past_key_values=fresh, max_new_tokens=3, do_sample=False
            )
            torch.testing.assert_close(cached, reference, rtol=0, atol=0)
            self.assertEqual(cache.cache.get_seq_length(), 24)
        cache.clear()
        self.assertIsNone(cache.cache)

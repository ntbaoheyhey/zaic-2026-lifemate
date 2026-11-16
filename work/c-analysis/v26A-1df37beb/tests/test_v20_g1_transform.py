import copy
import importlib.util
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from v20_g1_evaluate import attach_adapter

from lifemate.backends import TransformersBackend


@unittest.skipUnless(
    all(importlib.util.find_spec(name) for name in ("torch", "transformers", "peft")),
    "Optional model runtime",
)
class G1TransformTests(unittest.TestCase):
    def test_scaled_merged_cache_preserves_logits_and_sample_isolation(self):
        import torch
        from peft import LoraConfig, get_peft_model
        from transformers import Qwen3Config, Qwen3ForCausalLM

        threads = torch.get_num_threads()
        torch.set_num_threads(1)
        self.addCleanup(torch.set_num_threads, threads)
        torch.manual_seed(2026)
        config = Qwen3Config(
            vocab_size=67, hidden_size=32, intermediate_size=64,
            num_hidden_layers=2, num_attention_heads=2, num_key_value_heads=1,
            head_dim=16, max_position_embeddings=128, tie_word_embeddings=True,
            pad_token_id=0, eos_token_id=66,
        )
        base = Qwen3ForCausalLM(config).eval()
        trained = get_peft_model(
            copy.deepcopy(base),
            LoraConfig(
                task_type="CAUSAL_LM", r=4, lora_alpha=8,
                target_modules=["q_proj", "v_proj", "lm_head"], bias="none",
            ),
        ).eval()
        for name, param in trained.named_parameters():
            if "lora_B" in name:
                torch.nn.init.normal_(param, mean=0, std=0.03)
        first = torch.tensor([[1, 2, 3, 4, 5, 6, 7, 8] * 3 + [9, 10, 11]])
        second = torch.cat([first[:, :24], torch.tensor([[12, 13, 14, 15, 16, 17]])], 1)
        changed = second.clone()
        changed[0, 0] = 21
        with tempfile.TemporaryDirectory() as directory:
            trained.save_pretrained(directory)
            for alpha in (0.5, 0.75, 1.0):
                samples = []
                for transform in ("unmerged", "untied-merge-cache-i10"):
                    sample = SimpleNamespace(
                        backend=SimpleNamespace(model=copy.deepcopy(base), prefix_cache=None),
                        asr_count=0,
                    )
                    settings = {
                        "fit_spec": {"alpha": alpha, "inference_transform": transform},
                        "training": "fixture", "model": "fixture",
                    }
                    with patch(
                        "v20_g1_evaluate.verify_fit_checkpoint",
                        return_value=(Path(directory), {}),
                    ):
                        attach_adapter(sample, settings)
                    samples.append(sample)
                direct, cached = samples
                self.assertNotEqual(direct.fit_receipt, cached.fit_receipt)
                self.assertIsNone(direct.backend.prefix_cache)
                self.assertTrue(cached.merge_receipt["unchanged"])
                self.assertTrue(torch.equal(
                    cached.backend.model.get_input_embeddings().weight,
                    base.get_input_embeddings().weight,
                ))
                cache = cached.backend.prefix_cache
                self.assertTrue(cache.exact_boundary)
                with torch.inference_mode():
                    for tokens, boundary, reuse in (
                        (first, 24, 0), (second, 28, 24), (changed, 28, 0),
                    ):
                        with self.subTest(alpha=alpha, reuse=reuse, boundary=boundary):
                            working, reused = cache.prepare(
                                cached.backend.model, tokens,
                                tokens[0, :boundary].tolist(), time.monotonic() + 30,
                            )
                            expected = direct.backend.model(
                                tokens, use_cache=False, logits_to_keep=1,
                            ).logits
                            actual = cached.backend.model(
                                tokens[:, boundary:], past_key_values=working,
                                use_cache=True, logits_to_keep=1,
                            ).logits
                            torch.testing.assert_close(actual, expected, atol=1e-5, rtol=0)
                            self.assertEqual(reused, reuse)
                            self.assertEqual(cache.cache.get_seq_length(), boundary)
                TransformersBackend.start_sample(cached.backend)
                self.assertIsNone(cache.cache)
                self.assertEqual(cache.tokens, [])


if __name__ == "__main__":
    unittest.main()

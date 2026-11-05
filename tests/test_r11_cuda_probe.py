import importlib.util
import unittest
from unittest.mock import patch

from r11_cuda_probe import attach_final_adapter, audit_probe, tensor_fingerprint

AVAILABLE = all(importlib.util.find_spec(name) for name in ("torch", "peft"))


@unittest.skipUnless(AVAILABLE, "Pinned CUDA dependencies tested in CPU Docker")
class CudaProbeTests(unittest.TestCase):
    def setUp(self):
        import torch
        from transformers import Qwen3_5Config, Qwen3_5ForConditionalGeneration

        torch.manual_seed(2026)
        config = Qwen3_5Config(
            text_config={
                "hidden_size": 64,
                "intermediate_size": 128,
                "num_hidden_layers": 32,
                "num_attention_heads": 2,
                "num_key_value_heads": 1,
                "head_dim": 256,
                "vocab_size": 32,
                "layer_types": ["full_attention"] * 32,
                "full_attention_interval": 1,
                "tie_word_embeddings": True,
            },
            vision_config={
                "depth": 1,
                "hidden_size": 32,
                "intermediate_size": 64,
                "num_heads": 2,
                "out_hidden_size": 64,
            },
        )
        config._attn_implementation = "eager"
        self.model, self.trained = attach_final_adapter(
            Qwen3_5ForConditionalGeneration(config)
        )
        self.tokens = torch.tensor([1, 2, 3, 4, 5, 6])

    def test_actual_peft_updates_and_restores_without_frozen_parameter_changes(self):
        import torch

        before = {k: p.detach().clone() for k, p in self.trained.items()}
        frozen = tensor_fingerprint(self.model.named_parameters())
        for tokens, offset in ((self.tokens, 3), (self.tokens.flip(0), 2)):
            result = audit_probe(self.model, self.trained, tokens, offset)
            self.assertTrue(result["gate_pass"])
            self.assertEqual(result["loss_relative"], 0)
            self.assertGreater(result["changed_adapter_tensors"], 0)
            self.assertEqual(frozen, tensor_fingerprint(self.model.named_parameters()))
            self.assertTrue(
                all(torch.equal(p, before[k]) for k, p in self.trained.items())
            )

    def test_bad_parity_does_not_advance_or_preserve_update(self):
        import torch
        from r11_cuda_probe import completion_loss

        frozen = tensor_fingerprint(self.model.named_parameters())
        before = {k: p.detach().clone() for k, p in self.trained.items()}

        def changed(model, tokens, offset):
            loss = completion_loss(model, tokens, offset)
            return loss * (1.01 if torch.is_grad_enabled() else 1.0)

        with patch("r11_cuda_probe.completion_loss", changed):
            result = audit_probe(self.model, self.trained, self.tokens, 3)
        self.assertFalse(result["gate_pass"])
        self.assertNotIn("changed_adapter_tensors", result)
        self.assertEqual(frozen, tensor_fingerprint(self.model.named_parameters()))
        self.assertTrue(all(torch.equal(p, before[k]) for k, p in self.trained.items()))


if __name__ == "__main__":
    unittest.main()

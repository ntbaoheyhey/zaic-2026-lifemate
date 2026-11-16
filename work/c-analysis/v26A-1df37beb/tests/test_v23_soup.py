"""Soup must equal averaging two fully merged models, including the untied head."""

import copy
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path[:0] = [
    str(Path(__file__).resolve().parents[1] / p) for p in ("scripts", "src")
]
from v23_soup import merge_soup, second_spec


def specification():
    first = {
        "job": "first",
        "base_sha256": {"config.json": "base-pin"},
        "controller": {"timeout": 30},
        "alpha": 1.0,
        "inference_transform": "untied-merge-cache-i10",
    }
    return {
        **first,
        "soup": {
            "method": "uniform-merged-weights",
            "coefficients": [0.5, 0.5],
            "second": {**first, "job": "second"},
        },
    }


class SoupContractTests(unittest.TestCase):
    def test_rejects_mismatched_base_settings_or_nested_mixture(self):
        self.assertEqual(second_spec(specification())["job"], "second")
        for key, value in (
            ("base_sha256", {"config.json": "other"}),
            ("controller", {"timeout": 50}),
            ("alpha", 0.5),
            ("inference_transform", "unmerged"),
            ("soup", {}),
        ):
            spec = specification()
            spec["soup"]["second"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                second_spec(spec)
        for key, value in (("coefficients", [0.3, 0.7]), ("method", "factors")):
            spec = specification()
            spec["soup"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                second_spec(spec)


@unittest.skipUnless(
    all(importlib.util.find_spec(name) for name in ("torch", "peft", "transformers")),
    "Optional CPU Torch/PEFT runtime",
)
class SoupNumericalTests(unittest.TestCase):
    def setUp(self):
        import torch
        from transformers import Qwen3Config, Qwen3ForCausalLM

        threads = torch.get_num_threads()
        torch.set_num_threads(1)
        self.addCleanup(torch.set_num_threads, threads)
        torch.manual_seed(23)
        self.base = (
            Qwen3ForCausalLM(
                Qwen3Config(
                    vocab_size=67,
                    hidden_size=32,
                    intermediate_size=64,
                    num_hidden_layers=1,
                    num_attention_heads=2,
                    num_key_value_heads=1,
                    head_dim=16,
                    max_position_embeddings=128,
                    tie_word_embeddings=True,
                )
            )
            .half()
            .eval()
        )
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.adapters = [Path(self.directory.name) / str(i) for i in range(2)]
        for index, path in enumerate(self.adapters):
            self.make_adapter(path, index + 1)

    def make_adapter(self, path, seed, modules=None):
        import torch
        from peft import LoraConfig, get_peft_model

        torch.manual_seed(seed)
        model = get_peft_model(
            copy.deepcopy(self.base),
            LoraConfig(
                task_type="CAUSAL_LM",
                r=4,
                lora_alpha=8,
                lora_dropout=0,
                target_modules=modules or ["q_proj", "v_proj", "lm_head"],
                bias="none",
            ),
        ).eval()
        for name, param in model.named_parameters():
            if "lora_" in name:
                torch.nn.init.normal_(param, mean=0, std=0.15)
        model.save_pretrained(path)

    def load(self, index):
        from peft import PeftModel

        return PeftModel.from_pretrained(
            copy.deepcopy(self.base), self.adapters[index], is_trainable=False
        ).eval()

    def test_matches_full_merged_average_including_logits_and_bounded_chunks(self):
        import torch
        from v208_merge_probe import merge_without_embedding_drift
        from wiseft_audio import copy_soup, interpolate

        parents = [merge_without_embedding_drift(self.load(i)) for i in range(2)]
        expected = copy.deepcopy(parents[0])
        with torch.no_grad():
            for name, parameter in expected.named_parameters():
                parameter.copy_(
                    interpolate(
                        parameter,
                        dict(parents[0].named_parameters())[name],
                        dict(parents[1].named_parameters())[name],
                        (0.5, 0.5),
                    )
                )
        for budget in (7, 160, 4 * 1024 * 1024):
            sizes = []

            def observe(parameter, first, second, sizes=sizes, **kwargs):
                sizes.append(first.numel())
                return copy_soup(parameter, first, second, **kwargs)

            with patch("wiseft_audio.copy_soup", side_effect=observe):
                actual = merge_soup(
                    self.load(0), self.adapters[1], chunk_elements=budget
                )
            self.assertLessEqual(max(sizes), budget)
            expected_state = dict(expected.named_parameters())
            self.assertEqual(set(dict(actual.named_parameters())), set(expected_state))
            for name, parameter in actual.named_parameters():
                self.assertTrue(torch.equal(parameter, expected_state[name]), name)
            self.assertTrue(
                torch.equal(
                    actual.get_input_embeddings().weight,
                    self.base.get_input_embeddings().weight,
                )
            )
            self.assertNotEqual(
                actual.get_input_embeddings().weight.data_ptr(),
                actual.get_output_embeddings().weight.data_ptr(),
            )
            tokens = torch.tensor([[1, 3, 8, 12]])
            with torch.no_grad():
                torch.testing.assert_close(
                    actual(tokens).logits, expected(tokens).logits, rtol=0, atol=0
                )

    def test_module_mismatch_fails_before_changing_base_weights(self):
        import torch

        path = Path(self.directory.name) / "mismatch"
        self.make_adapter(path, 3, ["q_proj", "lm_head"])
        model = self.load(0)
        before = {
            n: p.detach().clone()
            for n, p in model.named_parameters()
            if "lora_" not in n
        }
        with self.assertRaises(ValueError):
            merge_soup(model, path)
        for name, parameter in model.named_parameters():
            if name in before:
                self.assertTrue(torch.equal(parameter, before[name]), name)

    def test_attach_adapter_checks_both_parents_and_keeps_i10_cache(self):
        from v20_g1_evaluate import attach_adapter

        sample = SimpleNamespace(
            backend=SimpleNamespace(model=copy.deepcopy(self.base)), asr_count=0
        )
        settings = {
            "fit_spec": specification(),
            "training": "main",
            "soup_training": "second",
            "model": "base",
        }
        with patch(
            "v20_g1_evaluate.verify_fit_checkpoint",
            side_effect=[
                (self.adapters[0], {}),
                (self.adapters[1], {}),
            ],
        ) as verify:
            attach_adapter(sample, settings)
        self.assertEqual(
            [c.args[:2] for c in verify.call_args_list],
            [("main", "base"), ("second", "base")],
        )
        self.assertTrue(sample.backend.prefix_cache.exact_boundary)
        self.assertTrue(sample.merge_receipt["unchanged"])
        self.assertEqual(sample.merge_receipt["soup"]["coefficients"], [0.5, 0.5])
        self.assertFalse(
            any("lora_" in n for n, _ in sample.backend.model.named_parameters())
        )


if __name__ == "__main__":
    unittest.main()

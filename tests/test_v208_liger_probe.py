import copy
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v208_liger_probe import fused_blocks, select_rows, verdict
from v208_merge_worker import LIGER_WHEEL, liger_wheel, probe_spec


class LigerProbeTests(unittest.TestCase):
    def test_unreviewed_dependency_bytes_never_reach_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "vendor" / LIGER_WHEEL
            with patch(
                "urllib.request.urlopen", return_value=io.BytesIO(b"changed")
            ) as network:
                with self.assertRaisesRegex(ValueError, "reviewed release"):
                    liger_wheel(tmp)
                self.assertFalse(target.exists())
                self.assertEqual(network.call_args.kwargs["timeout"], 60)
            target.parent.mkdir()
            target.write_bytes(b"changed cache")
            with patch("urllib.request.urlopen") as network:
                with self.assertRaisesRegex(ValueError, "staged"):
                    liger_wheel(tmp)
                network.assert_not_called()

    def records(self):
        return [
            {
                "pair": i,
                "baseline": {"seconds": 10.0, "loss": 1.0, "peak_bytes": 100},
                "fused": {"seconds": 9.0, "loss": 1.001, "peak_bytes": 100},
                "loss_abs_difference": 0.001,
                "gradient_relative_l2": 0.01,
            }
            for i in range(6)
        ]

    def test_numerical_runtime_gate_never_authorizes_quality_or_long_run(self):
        records = self.records()
        result = verdict(records)
        self.assertEqual(result["status"], "PASS_NUMERICAL_RUNTIME")
        self.assertFalse(result["long_run_authorized"])
        self.assertFalse(result["quality_measured"])
        for field, value in (
            ("loss_abs_difference", 0.00101),
            ("gradient_relative_l2", 0.01001),
        ):
            changed = copy.deepcopy(records)
            changed[0][field] = value
            self.assertEqual(verdict(changed)["status"], "FAIL_NUMERICAL_RUNTIME")
        for field, value in (("seconds", 9.01), ("peak_bytes", 101)):
            changed = copy.deepcopy(records)
            for row in changed:
                row["fused"][field] = value
            self.assertEqual(verdict(changed)["status"], "FAIL_NUMERICAL_RUNTIME")
        for field in ("seconds", "loss", "peak_bytes"):
            changed = copy.deepcopy(records)
            changed[0]["fused"][field] = float("nan")
            with self.assertRaises(ValueError):
                verdict(changed)
        with self.assertRaises(ValueError):
            verdict(records[:-1])

    def test_length_strata_are_repeated_in_reverse_order(self):
        rows = [{"id": str(i), "input_ids": [0] * (i + 1)} for i in range(100)]
        self.assertEqual(
            [len(r["input_ids"]) for r in select_rows(rows[::-1])],
            [1, 50, 100, 100, 50, 1],
        )
        with self.assertRaises(ValueError):
            select_rows(rows[:-1] + [rows[0]])

    def test_worker_keeps_no_update_and_per_attempt_cap(self):
        plan = {
            "initiative": "I11",
            "authorization": "USER PRE-APPROVED v20.6",
            "hard_wall_seconds": 2700,
            "training": False,
            "backward_only": True,
            "optimizer_updates": 0,
            "packages": {"liger-kernel": "0.8.5"},
        }
        self.assertEqual(probe_spec(plan), (2700, "v208_liger_probe.py"))
        for change in (
            {"hard_wall_seconds": 2701},
            {"training": True},
            {"optimizer_updates": 1},
            {"backward_only": False},
            {"packages": {}},
        ):
            with self.assertRaises(ValueError):
                probe_spec(plan | change)
        self.assertEqual(
            probe_spec(plan | {"initiative": "F1-I10", "hard_wall_seconds": 9000}),
            (9000, "v208_fit_recheck.py"),
        )

    @unittest.skipUnless(importlib.util.find_spec("torch"), "optional model runtime")
    def test_real_lora_head_gradients_and_rollback_survive_method_patch(self):
        import torch
        from peft import LoraConfig, get_peft_model
        from transformers import Qwen3Config, Qwen3ForCausalLM
        from v20_g0_cuda import assistant_logits

        torch.manual_seed(17)
        model = get_peft_model(
            Qwen3ForCausalLM(
                Qwen3Config(
                    vocab_size=31,
                    hidden_size=16,
                    intermediate_size=32,
                    num_hidden_layers=2,
                    num_attention_heads=2,
                    num_key_value_heads=1,
                    head_dim=8,
                    tie_word_embeddings=True,
                    attn_implementation="eager",
                )
            ),
            LoraConfig(
                r=2,
                lora_alpha=4,
                target_modules=[
                    "q_proj",
                    "gate_proj",
                    "up_proj",
                    "down_proj",
                    "lm_head",
                ],
                task_type="CAUSAL_LM",
                lora_dropout=0,
            ),
        )
        for name, parameter in model.named_parameters():
            if "lora_B" in name:
                torch.nn.init.normal_(parameter, std=0.02)
        model.gradient_checkpointing_enable(
            gradient_checkpointing_kwargs={"use_reentrant": False}
        )
        model.enable_input_require_grads()
        model.train()
        before = {
            name: (id(p), p.detach().clone()) for name, p in model.named_parameters()
        }
        methods = {
            id(m): dict(m.__dict__)
            for m in model.modules()
            if type(m).__name__ in {"Qwen3RMSNorm", "Qwen3MLP"}
        }
        row = {"input_ids": [1, 4, 6, 8, 9, 3], "labels": [-100, -100, 6, 8, -100, 3]}

        def torch_norm(module, hidden):
            value = hidden.float()
            value = value * torch.rsqrt(
                value.pow(2).mean(-1, keepdim=True) + module.variance_epsilon
            )
            return module.weight * value.to(hidden.dtype)

        def torch_mlp(module, hidden):
            return module.down_proj(
                torch.nn.functional.silu(module.gate_proj(hidden))
                * module.up_proj(hidden)
            )

        def backward():
            model.zero_grad(set_to_none=True)
            logits, labels = assistant_logits(model, row)
            loss = torch.nn.functional.cross_entropy(logits.float(), labels)
            loss.backward()
            gradients = {
                n: p.grad.clone()
                for n, p in model.named_parameters()
                if p.requires_grad
            }
            return logits.detach(), gradients

        expected, baseline = backward()
        with fused_blocks(model, (torch_norm, torch_mlp)) as counts:
            actual, changed = backward()
            self.assertEqual(counts, {"norm": 9, "mlp": 2})
            self.assertTrue(
                any(
                    "lm_head" in n and torch.count_nonzero(g)
                    for n, g in changed.items()
                )
            )
            torch.testing.assert_close(actual, expected, rtol=0, atol=1e-6)
            for name, gradient in baseline.items():
                torch.testing.assert_close(
                    changed[name], gradient, rtol=1e-5, atol=1e-6
                )
        with (
            self.assertRaisesRegex(RuntimeError, "deliberate"),
            fused_blocks(model, (torch_norm, torch_mlp)),
        ):
            raise RuntimeError("deliberate")
        for name, p in model.named_parameters():
            self.assertEqual(id(p), before[name][0])
            torch.testing.assert_close(p, before[name][1], rtol=0, atol=0)
        for module in model.modules():
            if id(module) in methods:
                self.assertEqual(set(module.__dict__), set(methods[id(module)]))
                for key in (
                    "forward",
                    "offset",
                    "casting_mode",
                    "in_place",
                    "row_mode",
                ):
                    if key in methods[id(module)]:
                        self.assertIs(module.__dict__[key], methods[id(module)][key])


if __name__ == "__main__":
    unittest.main()

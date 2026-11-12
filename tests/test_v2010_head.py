import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v2010_head import freeze_head, head_snapshot, pilot_pass
from v2010_stable import fingerprint, recipe


class FrozenHeadTests(unittest.TestCase):
    def test_boundary_requires_pilot_quality_and_frozen_head_evidence(self):
        from test_v2010_stable import StableTests
        from v2010_score import boundary
        from v2010_stable import source_order

        control = StableTests().config(1800)
        cfg = dict(
            control,
            fit_arm="I23",
            initiative="I23",
            freeze_output_head=True,
            head_control_fingerprint=fingerprint(control),
        )
        plan = {"job": "fixture", "hard_wall_seconds": 12600}
        training = {
            "source_config": cfg,
            "epoch": 1,
            "complete": False,
            "segment_sources": 800,
            "next_position": {"epoch": 0, "cursor": 800},
            "guard": {
                "fingerprint": fingerprint(cfg),
                "epoch": 0,
                "cursor": 800,
                "sources_seen": 800,
                "loss_guard_stop": False,
            },
            "frozen_head": {
                "before": {"A": "a", "B": "b"},
                "after": {"A": "a", "B": "b"},
            },
        }
        order = source_order(1800, 0)
        steps = [
            {"source": str(order[p]), "position": p, "epoch": 1} for p in range(800)
        ]
        quality = {
            "complete": True,
            "expected": 20,
            "score": 39,
            "timeouts": 0,
            "execution_errors": 0,
        }
        collection = {"job": "fixture", "gpu_hours_actual": 1}
        wall = {"elapsed_seconds": 3500, "hard_budget_seconds": 12600}
        run = lambda: boundary(plan, cfg, training, steps, quality, collection, wall)
        self.assertFalse(run()["continuation_eligible"])
        quality["score"] = 40
        self.assertTrue(run()["continuation_eligible"])
        self.assertFalse(run()["g1_pass"])
        training["frozen_head"]["after"]["B"] = "changed"
        with self.assertRaises(ValueError):
            run()

    def test_pilot_does_not_bypass_guard_or_full_quality(self):
        report = {
            "sources_seen": 800,
            "guard_status": "CONTINUE",
            "h20": {
                "complete": True,
                "score": 40,
                "timeouts": 4,
                "execution_errors": 0,
            },
        }
        self.assertTrue(pilot_pass(report))
        for change in ({"sources_seen": 799}, {"guard_status": "STOP"}):
            self.assertFalse(pilot_pass({**report, **change}))
        for change in (
            {"complete": False},
            {"score": 39.99},
            {"timeouts": 5},
            {"execution_errors": 1},
        ):
            self.assertFalse(pilot_pass({**report, "h20": {**report["h20"], **change}}))

    def test_recipe_binds_control_and_refuses_warm_start(self):
        from test_v2010_stable import StableTests

        control = StableTests().config()
        rows = [{"id": sid} for sid in control["source_ids"]]
        cfg = dict(
            control,
            fit_arm="I23",
            initiative="I23",
            freeze_output_head=True,
            head_control_fingerprint=fingerprint(control),
        )
        self.assertEqual(recipe(cfg, rows), recipe(control, rows))
        self.assertNotEqual(fingerprint(cfg), fingerprint(control))
        for change in (
            {"learning_rate": 5e-5},
            {"freeze_output_head": False},
            {"warm_start_directory": "retained"},
            {"hard_wall_seconds": 14401},
            {"head_control_fingerprint": "x"},
        ):
            with self.assertRaises(ValueError):
                recipe({**cfg, **change}, rows)
        with self.assertRaises(ValueError):
            recipe({**control, "freeze_output_head": True}, rows)

    def model(self):
        try:
            import torch
            from peft import LoraConfig, get_peft_model
            from transformers import Qwen3Config, Qwen3ForCausalLM
        except ImportError:
            self.skipTest("Optional CPU Torch/PEFT dependency")
        from v20_g0_cuda import module_names

        torch.manual_seed(2026)
        model = Qwen3ForCausalLM(
            Qwen3Config(
                vocab_size=128,
                hidden_size=32,
                intermediate_size=64,
                num_hidden_layers=1,
                num_attention_heads=2,
                num_key_value_heads=2,
                head_dim=16,
                tie_word_embeddings=True,
            )
        )
        modules = module_names(
            [n for n, m in model.named_modules() if isinstance(m, torch.nn.Linear)]
        )
        return get_peft_model(
            model,
            LoraConfig(
                r=64,
                lora_alpha=128,
                target_modules=modules,
                lora_dropout=0,
                bias="none",
                task_type="CAUSAL_LM",
            ),
        ).eval()

    def test_body_learns_with_identical_initial_logits_and_immutable_head(self):
        model = self.model()
        import torch
        from peft import get_peft_model_state_dict
        from v208_merge_probe import merge_without_embedding_drift

        control = copy.deepcopy(model)
        before_rng = torch.get_rng_state().clone()
        frozen = freeze_head(model)
        self.assertTrue(torch.equal(before_rng, torch.get_rng_state()))
        for left, right in zip(model.parameters(), control.parameters(), strict=True):
            self.assertTrue(torch.equal(left, right))
        tokens = torch.tensor([[4, 6, 19, 23]])
        with torch.no_grad():
            torch.testing.assert_close(
                model(tokens).logits, control(tokens).logits, rtol=0, atol=0
            )
        adapter_before = {
            k: v.clone() for k, v in get_peft_model_state_dict(model).items()
        }
        optimizer = torch.optim.AdamW(
            [p for p in model.parameters() if p.requires_grad], lr=0.01, weight_decay=0
        )
        for _ in range(2):
            optimizer.zero_grad(set_to_none=True)
            model(tokens, labels=tokens).loss.backward()
            optimizer.step()
        self.assertEqual(head_snapshot(model), frozen)
        after = get_peft_model_state_dict(model)
        self.assertEqual(set(after), set(adapter_before))
        self.assertTrue(
            any(
                not torch.equal(v, after[k])
                for k, v in adapter_before.items()
                if ".lm_head." not in k
            )
        )
        with tempfile.TemporaryDirectory() as path:
            from safetensors.torch import load_file

            model.save_pretrained(path, safe_serialization=True)
            saved = load_file(Path(path) / "adapter_model.safetensors")
            self.assertEqual(set(saved), set(after))
            self.assertEqual(sum(".lm_head.lora_" in k for k in saved), 2)
        embedding_before = model.get_input_embeddings().weight.detach().clone()
        with torch.no_grad():
            logits_before = model(tokens).logits
            merged = merge_without_embedding_drift(model)
            torch.testing.assert_close(
                logits_before, merged(tokens).logits, rtol=1e-4, atol=1e-6
            )
        self.assertTrue(
            torch.equal(merged.get_input_embeddings().weight, embedding_before)
        )
        self.assertTrue(
            torch.equal(merged.get_output_embeddings().weight, embedding_before)
        )

    def test_rejects_trained_head_without_resetting_it(self):
        model = self.model()
        import torch

        head = next(p for n, p in model.named_parameters() if ".lm_head.lora_B." in n)
        with torch.no_grad():
            head.fill_(0.01)
        before = head.clone()
        with self.assertRaises(ValueError):
            freeze_head(model)
        self.assertTrue(torch.equal(head, before))
        self.assertTrue(head.requires_grad)


if __name__ == "__main__":
    unittest.main()

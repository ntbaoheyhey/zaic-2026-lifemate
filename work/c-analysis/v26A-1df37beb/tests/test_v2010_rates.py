import contextlib
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_train_core import cosine_lr
from v2010_rates import parameter_groups, set_learning_rate, validate_optimizer
from v2010_stable import fingerprint, recipe, source_order, train_segment


class FactorRateTests(unittest.TestCase):
    def config(self, count=805):
        from test_v2010_dose import GoldDoseTests

        _, control, rows = GoldDoseTests().config(count)
        config = dict(
            control,
            fit_arm="I25",
            initiative="I25",
            lora_b_to_a_ratio=4,
            rates_control_fingerprint=fingerprint(control),
        )
        return control, config, rows

    def test_recipe_preserves_control_and_rejects_unregistered_changes(self):
        control, config, rows = self.config()
        self.assertEqual(recipe(config, rows), recipe(control, rows))
        self.assertNotEqual(fingerprint(config), fingerprint(control))
        for change in (
            {"lora_b_to_a_ratio": 16},
            {"learning_rate": 2e-4},
            {"gradient_accumulation": 16},
            {"rates_control_fingerprint": "different"},
            {"freeze_output_head": True},
            {"warm_start_directory": "old"},
            {"hard_wall_seconds": 14401},
            {"initiative": "I24"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                recipe({**config, **change}, rows)
        with self.assertRaises(ValueError):
            recipe({**control, "lora_b_to_a_ratio": 4}, rows)
        with self.assertRaises(ValueError):
            recipe(config, [{**rows[0], "kind": "U2"}] + rows[1:])

    def test_group_membership_is_complete_paired_and_includes_head(self):
        trained = {
            f"{module}.lora_{factor}.default.weight": object()
            for module in ("model.block", "model.lm_head")
            for factor in ("A", "B")
        }
        groups = parameter_groups(trained)
        self.assertEqual([g["lr_multiplier"] for g in groups], [0.25, 1])
        self.assertEqual([len(g["params"]) for g in groups], [2, 2])
        for changed in (
            {**trained, "extra.weight": object()},
            {k: v for k, v in trained.items() if "lm_head.lora_B" not in k},
            dict.fromkeys(trained, object()),
        ):
            with self.assertRaises(ValueError):
                parameter_groups(changed)

    def test_scheduled_rates_and_resume_group_contract(self):
        trained = {f"x.lora_{factor}.default.weight": object() for factor in "AB"}
        optimizer = type("Optimizer", (), {"param_groups": parameter_groups(trained)})()
        _, config, _ = self.config()
        validate_optimizer(optimizer, trained, config)
        for step in (0, 1, 80, 800, 1609):
            lr = cosine_lr(step, 1610, peak=5e-5, warmup_ratio=0.05)
            rates = set_learning_rate(optimizer, lr)
            self.assertEqual(rates, {"lr_A": lr / 4, "lr_B": lr})
        optimizer.param_groups[0]["lr_multiplier"] = 1
        with self.assertRaises(ValueError):
            validate_optimizer(optimizer, trained, config)

    def test_split_training_matches_independent_two_rate_adam(self):
        try:
            import torch
        except ImportError:
            self.skipTest("Optional CPU torch/PEFT unavailable")

        class Model(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.block = torch.nn.Module()
                for factor in "AB":
                    setattr(
                        self.block,
                        "lora_" + factor,
                        torch.nn.ModuleDict(
                            {"default": torch.nn.Linear(2, 2, bias=False)}
                        ),
                    )
                torch.nn.init.zeros_(self.block.lora_B.default.weight)

            def forward(self, x):
                return self.block.lora_B.default(self.block.lora_A.default(x))

            def save_pretrained(self, path, **kwargs):
                path.mkdir()
                torch.save(self.state_dict(), path / "weights.pt")

        _, cfg, rows = self.config()
        schedule = recipe(cfg, rows)
        torch.manual_seed(2026)
        model = Model()
        reference = copy.deepcopy(model)
        optimizer = torch.optim.AdamW(
            parameter_groups(dict(model.named_parameters())), weight_decay=0
        )
        # Separate optimizers provide an independent reference for each factor.
        reference_a = torch.optim.AdamW(
            reference.block.lora_A.parameters(), weight_decay=0
        )
        reference_b = torch.optim.AdamW(
            reference.block.lora_B.parameters(), weight_decay=0
        )
        x, target = torch.tensor([[0.1, -0.2]]), torch.tensor([1])
        logits = lambda m, row: (m(x), target)
        for update in range(len(rows)):
            reference.zero_grad(set_to_none=True)
            lr = cosine_lr(update, 2 * len(rows), peak=5e-5, warmup_ratio=0.05)
            reference_a.param_groups[0]["lr"] = lr / 4
            reference_b.param_groups[0]["lr"] = lr
            torch.nn.functional.cross_entropy(reference(x), target).backward()
            torch.nn.utils.clip_grad_norm_(reference.parameters(), 1.0)
            reference_a.step()
            reference_b.step()
        with tempfile.TemporaryDirectory() as directory:
            first, second = Path(directory) / "first", Path(directory) / "second"
            first.mkdir()
            second.mkdir()
            with (
                patch("v20_g0_cuda.assistant_logits", logits),
                patch(
                    "peft.helpers.disable_input_dtype_casting",
                    lambda *a, **k: contextlib.nullcontext(),
                ),
                patch("torch.autocast", lambda *a, **k: contextlib.nullcontext()),
                patch("torch.cuda.get_rng_state_all", return_value=[]),
                patch("torch.cuda.set_rng_state_all"),
            ):
                train_segment(
                    model,
                    optimizer,
                    torch.amp.GradScaler("cpu", enabled=False),
                    dict(model.named_parameters()),
                    cfg,
                    rows,
                    schedule,
                    first,
                    600,
                    None,
                )
                restarted = Model()
                restarted.load_state_dict(
                    torch.load(first / "adapter/weights.pt", weights_only=True)
                )
                fresh = torch.optim.AdamW(
                    parameter_groups(dict(restarted.named_parameters())), weight_decay=0
                )
                result = train_segment(
                    restarted,
                    fresh,
                    torch.amp.GradScaler("cpu", enabled=False),
                    dict(restarted.named_parameters()),
                    cfg,
                    rows,
                    schedule,
                    second,
                    600,
                    first,
                )
            self.assertTrue(result["complete"])
            self.assertEqual(result["updates"], 805)
            steps = [
                json.loads(line)
                for p in (first, second)
                for line in (p / "steps.jsonl").read_text().splitlines()
            ]
            self.assertEqual(
                [r["source"] for r in steps],
                [rows[i]["id"] for i in source_order(len(rows), 0)],
            )
            self.assertTrue(all(r["lr_B"] == r["lr"] == 4 * r["lr_A"] for r in steps))
            for actual, expected in zip(
                restarted.parameters(), reference.parameters(), strict=True
            ):
                self.assertTrue(torch.equal(actual, expected))
            for actual_group, expected_optimizer in zip(
                fresh.param_groups, (reference_a, reference_b), strict=True
            ):
                expected_parameter = expected_optimizer.param_groups[0]["params"][0]
                for key, actual in fresh.state[actual_group["params"][0]].items():
                    self.assertTrue(
                        torch.equal(
                            actual, expected_optimizer.state[expected_parameter][key]
                        )
                    )


if __name__ == "__main__":
    unittest.main()

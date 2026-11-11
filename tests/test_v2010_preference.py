import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v2010_preference import pair_backward, recipe
from v2010_score_preference import comparison


class PreferenceContractTests(unittest.TestCase):
    def test_quality_requires_comparison_and_complete_exposure(self):
        def arm(name, heldout, train):
            return {
                "arm": name,
                "paired_contract": "same",
                "positive_exposure": [1, 2],
                "parent_adapter": "same",
                "training_complete": True,
                "within_cap": True,
                "panels": {
                    p: {
                        "complete": True,
                        "score": score,
                        "timeouts": 0,
                        "execution_errors": 0,
                    }
                    for p, score in (("h50", heldout), ("train45", train))
                },
            }

        p, s = arm("I17-P", 51, 70), arm("I17-S", 48, 65)
        self.assertEqual(comparison(p, s)["status"], "PASS")
        self.assertEqual(
            comparison({**p, "training_complete": False}, s)["status"], "INCOMPLETE"
        )
        self.assertEqual(comparison(arm("I17-P", 50.9, 70), s)["status"], "FAIL")
        with self.assertRaises(ValueError):
            comparison({**p, "positive_exposure": [2, 1]}, s)
        partial = {
            **p,
            "training_complete": False,
            "positive_exposure": [1],
            "panels": {"h50": {"complete": False}, "train45": {"complete": False}},
        }
        self.assertEqual(comparison(partial, s)["status"], "INCOMPLETE")
        self.assertIsNone(comparison(partial, s)["h50_difference"])

    def config(self):
        rows = [{"id": str(i), "parent_id": str(i % 45)} for i in range(88)]
        return {
            "initiative": "I17",
            "authorization": "USER PRE-APPROVED v20.6",
            "epochs": 1,
            "learning_rate": 2e-5,
            "gradient_accumulation": 4,
            "warmup_ratio": 0.05,
            "grad_clip": 1.0,
            "rank": 64,
            "supervision": "all",
            "parallelism": "single",
            "compact_json": False,
            "lora_input_autocast": True,
            "hard_wall_seconds": 7200,
            "preference_beta": 2.0,
            "preference_margin": 1.0,
            "fit_arm": "I17-P",
            "preference_weight": 0.1,
            "source_ids": [r["id"] for r in rows],
            "excluded_ancestry": ["heldout"],
            "data_verdict_sha256": "a" * 64,
            "warm_start_spec": {"epoch": 6},
            "controller": {"timeout": 30},
        }, rows

    def test_fixed_recipe_and_complete_clean_pair_coverage(self):
        cfg, rows = self.config()
        self.assertEqual(recipe(cfg, rows)["schedule_total_updates"], 22)
        self.assertEqual(
            recipe({**cfg, "fit_arm": "I17-S", "preference_weight": 0}, rows),
            recipe(cfg, rows),
        )
        for key, value in [
            ("epochs", 2),
            ("supervision", "current"),
            ("preference_weight", 0.2),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                recipe({**cfg, key: value}, rows)
        with self.assertRaises(ValueError):
            recipe(cfg, rows[:-1])
        with self.assertRaises(ValueError):
            recipe({**cfg, "excluded_ancestry": ["0"]}, rows)


@unittest.skipUnless(importlib.util.find_spec("torch"), "Torch CPU parity environment")
class PreferenceGradientTests(unittest.TestCase):
    def test_sequential_gradients_equal_joint_autograd_with_shared_parameters(self):
        import torch

        torch.manual_seed(2026)
        source = torch.randn(7, 7, dtype=torch.float64)
        pair = {
            "chosen": ([0, 1, 2, 3], [1, 2, 3, 4], [False, True, True, True]),
            "rejected": ([0, 2, 4], [1, 4, 6], [False, True, True]),
        }
        for weight in (0.0, 0.1):
            joint = source.clone().requires_grad_()
            sequential = source.clone().requires_grad_()

            def forward(parameter, row):
                inputs, targets, mask = row
                nll = torch.nn.functional.cross_entropy(
                    parameter[inputs], torch.tensor(targets), reduction="none"
                )
                return nll.mean(), -nll[mask].mean()

            sft, chosen = forward(joint, pair["chosen"])
            _, rejected = forward(joint, pair["rejected"])
            direct = sft + weight * torch.nn.functional.softplus(
                1 - 2 * (chosen - rejected)
            )
            (direct / 3).backward()
            report = pair_backward(
                lambda row, parameter=sequential: forward(parameter, row),
                pair,
                lambda loss: loss.backward(),
                preference_weight=weight,
                scale=1 / 3,
            )
            torch.testing.assert_close(
                joint.grad, sequential.grad, atol=1e-12, rtol=1e-12
            )
            self.assertAlmostEqual(float(direct.detach()), report["loss"], places=12)

    def test_sft_control_never_scores_rejected_and_retains_history_gradient(self):
        import torch

        parameter = torch.tensor([0.2, 0.3], dtype=torch.float64, requires_grad=True)
        seen = []

        def forward(row):
            seen.append(row)
            return (parameter**2).mean(), -(parameter[1] ** 2)

        pair_backward(
            forward,
            {"chosen": "positive", "rejected": "negative"},
            lambda loss: loss.backward(),
            preference_weight=0,
        )
        self.assertEqual(seen, ["positive"])
        self.assertNotEqual(float(parameter.grad[0]), 0)

    def test_preference_coefficient_moves_both_sides_in_correct_direction(self):
        import torch

        parameter = torch.tensor([-0.6, -0.2], requires_grad=True)

        def forward(side):
            return parameter.sum() * 0, parameter[side]

        pair_backward(
            forward,
            {"chosen": 0, "rejected": 1},
            lambda loss: loss.backward(),
            preference_weight=0.1,
        )
        self.assertLess(float(parameter.grad[0]), 0)
        self.assertGreater(float(parameter.grad[1]), 0)


if __name__ == "__main__":
    unittest.main()

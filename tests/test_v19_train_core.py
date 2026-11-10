import copy
import unittest

from v15_train_core import validate_rows as route_rows
from v19_train_core import (
    source_weights,
    training_deadline,
    validate_completion,
    validate_rows,
)


def fixture():
    config = {
        "recipe": "v19-R2",
        "epochs": 1,
        "max_seq_length": 16384,
        "num_layers": 32,
        "expected_modules": 248,
        "expected_adapter_parameters": 129859584,
        "expected_base_parameters": 4539265536,
        "base_quantization": "nf4",
        "bitsandbytes_version": "0.50.2",
        "cuda_placement": "two-gpu-layer-split",
        "retrieval": "none",
        "accumulation": 8,
        "learning_rate": 2e-4,
        "warmup_ratio": 0.03,
        "seed": 2026,
        "source_balance": "equal-groups-parents-variants",
        "wall_budget_seconds": 14400,
        "training_budget_seconds": 10800,
        "save_reserve_seconds": 300,
        "lora": {"rank": 64, "alpha": 128, "dropout": 0.05},
        "expected_pairs": 7,
        "optimizer_updates": 1,
        "checkpoint_policy": {
            "planned_updates": 1,
            "percentages": [50, 75, 100, 125],
            "wall_seconds": 43200,
            "retain_all": True,
        },
        "allowed_sources": ["gold", "s1", "s1-paraphrase", "s2"],
        "heldout_sources": ["H150", "u11"],
        "eligible_train_sources": ["gold"],
        "heldout_families": ["unseen"],
        "sources": {},
    }
    rows = []
    for sid, count, ask in [
        ("gold", 2, False),
        ("s1", 2, False),
        ("s1-paraphrase", 2, False),
        ("s2", 1, True),
    ]:
        group = "gold" if sid == "gold" else "synthetic"
        mode = "gold" if group == "gold" else "verified_synthetic"
        config["sources"][sid] = {
            "parent_id": sid.split("-")[0],
            "group": group,
            "input_mode": mode,
            "purpose": "train",
            "verified": True,
            "template_families": ["seen"],
            "decisions": count,
            "ends_in_ask": ask,
        }
        for step in range(count):
            terminal = step == count - 1 and not ask
            rows.append(
                {
                    "id": f"{sid}:{step}",
                    "source_id": sid,
                    "step": step,
                    "terminal": terminal,
                    "controller": "native",
                    "input_mode": mode,
                    "prompt_tokens": 10,
                    "completion_tokens": 1 if terminal else 4,
                    "total_tokens": 11 if terminal else 14,
                    "completion": "<|im_end|>" if terminal else "call<|im_end|>",
                }
            )
    return rows, config


class V19TrainingTests(unittest.TestCase):
    def test_complete_native_synthetic_rows_use_explicit_recipe_route(self):
        rows, config = fixture()
        route_rows(rows, config)
        for mode in ("asr", "teacher", "gold"):
            bad = copy.deepcopy(rows)
            bad[2]["input_mode"] = mode
            with self.assertRaises(ValueError):
                validate_rows(bad, config)

    def test_rejects_heldout_family_parent_and_unverified_synthetic(self):
        rows, config = fixture()
        for field, value in [
            ("parent_id", "u11"),
            ("template_families", ["seen", "unseen"]),
            ("verified", False),
            ("purpose", "heldout_never_train"),
            ("parent_id", "gold"),
        ]:
            bad = copy.deepcopy(config)
            bad["sources"]["s1"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_rows(rows, bad)

    def test_rejects_missing_duplicate_and_partial_trajectories(self):
        rows, config = fixture()
        for candidate in (rows[:-1], rows + [rows[0]], rows[:2] + rows[3:]):
            with self.assertRaises(ValueError):
                validate_rows(candidate, config)
        for field, value in [
            ("step", 2),
            ("terminal", True),
            ("state_hash", "hidden"),
            ("completion", "call<|im_end|>\n"),
            ("prompt_tokens", 16300),
        ]:
            bad = copy.deepcopy(rows)
            bad[2][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_rows(bad, config)

    def test_source_balancing_does_not_overweight_paraphrases_or_long_tasks(self):
        rows, config = fixture()
        weights = source_weights(rows, config)
        totals = {}
        for row, weight in zip(rows, weights, strict=True):
            sid = row["source_id"]
            totals[sid] = totals.get(sid, 0) + weight
        self.assertAlmostEqual(sum(weights), len(rows))
        self.assertAlmostEqual(totals["gold"], sum(weights) / 2)
        self.assertAlmostEqual(totals["s1"] + totals["s1-paraphrase"], totals["s2"])
        self.assertEqual(totals["s1"], totals["s1-paraphrase"])

    def test_budget_accounts_for_setup_and_leaves_save_reserve(self):
        _, config = fixture()
        self.assertEqual(training_deadline(config, 0, 1000, 10800), 11800)
        self.assertEqual(training_deadline(config, 0, 10000, 10800), 14100)
        for seconds in (59, 10801, 14400):
            with self.assertRaises(ValueError):
                training_deadline(config, 0, 0, seconds)

    def test_only_the_complete_unskipped_single_pass_is_evaluation_eligible(self):
        _, config = fixture()
        record = {
            "provenance": {"config": config},
            "status": "epoch-complete",
            "progress": {
                "epoch": 1,
                "cursor": 0,
                "optimizer_updates": 1,
                "attempts": 1,
            },
        }
        validate_completion(record, config)
        for field, value in [("epoch", 0), ("cursor", 4), ("attempts", 2)]:
            bad = copy.deepcopy(record)
            bad["progress"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_completion(bad, config)
        for status in ("failed", "time-boundary", "running", "complete"):
            with self.subTest(status=status), self.assertRaises(ValueError):
                validate_completion({**record, "status": status}, config)
        changed = copy.deepcopy(record)
        changed["provenance"]["config"]["seed"] = 1
        with self.assertRaises(ValueError):
            validate_completion(changed, config)


if __name__ == "__main__":
    unittest.main()

import copy
import unittest

from v15_train_core import advance, epoch_order, validate_config, validate_progress


def config():
    return {
        "recipe": "v18-T1",
        "id": "T1",
        "epochs": 1,
        "optimizer_updates": 200,
        "max_seq_length": 16384,
        "num_layers": 16,
        "expected_modules": 124,
        "expected_adapter_parameters": 16232448,
        "base_quantization": "nf4",
        "bitsandbytes_version": "0.50.2",
        "cuda_placement": "two-gpu-layer-split",
        "retrieval": "mmr_quota",
        "accumulation": 8,
        "learning_rate": 1e-4,
        "warmup_ratio": 0.05,
        "seed": 2026,
        "expected_base_parameters": 4539265536,
        "lora": {"rank": 16, "alpha": 32, "dropout": 0.05},
        "allowed_sources": [f"train_{i}" for i in range(588)],
        "heldout_sources": [f"held_{i}" for i in range(323)],
        "holdout_apps": [f"app_{i}" for i in range(6)],
        "expected_pairs": 1900,
    }


class T1TrainingTest(unittest.TestCase):
    def test_fixed_recipe_rejects_extra_steps_layers_and_source_overlap(self):
        original = config()
        validate_config(original)
        for key, value in [
            ("optimizer_updates", 201),
            ("epochs", 2),
            ("num_layers", 32),
            ("expected_pairs", 1599),
            ("expected_modules", 248),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_config({**original, key: value})
        bad = copy.deepcopy(original)
        bad["heldout_sources"][0] = bad["allowed_sources"][0]
        with self.assertRaises(ValueError):
            validate_config(bad)

    def test_resume_and_overflow_reach_200_without_second_pass(self):
        c = config()
        p = {"epoch": 0, "cursor": 0, "optimizer_updates": 0, "attempts": 0}
        seen = []
        while p["optimizer_updates"] < c["optimizer_updates"]:
            order = epoch_order(c["expected_pairs"], c["seed"], p["epoch"])
            end = p["cursor"] + c["accumulation"]
            if p["attempts"] in (5, 101):
                p = advance(p, end, len(order), True)
                continue
            seen.extend(order[p["cursor"] : end])
            p = copy.deepcopy(advance(p, end, len(order), False))
            validate_progress(p, len(order), 8, 1)
        self.assertEqual(
            p, {"epoch": 0, "cursor": 1600, "optimizer_updates": 200, "attempts": 202}
        )
        self.assertEqual(len(seen), len(set(seen)))


if __name__ == "__main__":
    unittest.main()

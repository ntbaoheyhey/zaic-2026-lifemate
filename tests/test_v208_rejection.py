import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v208_merge_worker import probe_spec
from v208_rejection import SAMPLING, SamplingModel, trial_seed, validate_config


class RejectionPilotTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"id": f"train_{i}", "audio_text": "", "history": [], "context": {}}
            for i in range(100)
        ]
        self.config = {
            "initiative": "I12",
            "authorization": "USER PRE-APPROVED v20.6",
            "training": False,
            "sampling": dict(SAMPLING),
            "trials": 4,
            "source_ids": [r["id"] for r in self.rows],
            "excluded_ancestry": ["heldout"],
            "f1_source_ids": ["fitted"],
            "inference_transform": "untied-merge-cache-i10",
            "controller": {
                "timeout": 30,
                "max_tokens": 256,
                "context_limit": 16384,
                "controller": "native",
                "fewshot_token_budget": 0,
            },
        }

    def test_heldout_fitted_and_label_inputs_are_rejected(self):
        self.assertEqual(validate_config(self.config, self.rows), self.config["source_ids"])
        for key in ("excluded_ancestry", "f1_source_ids"):
            cfg = copy.deepcopy(self.config)
            cfg[key].append(self.rows[0]["id"])
            with self.assertRaises(ValueError):
                validate_config(cfg, self.rows)
        self.rows[0]["label"] = {}
        with self.assertRaises(ValueError):
            validate_config(self.config, self.rows)

    def test_distinct_reproducible_seeds_and_actual_sampling_override(self):
        seeds = {trial_seed(row["id"], n) for row in self.rows for n in range(1, 5)}
        self.assertEqual(len(seeds), 400)
        self.assertEqual(trial_seed("train_0", 1), trial_seed("train_0", 1))
        with self.assertRaises(ValueError):
            trial_seed("train_0", 5)

        class Model:
            def generate(self, *args, **kwargs):
                return kwargs

        model = Model()
        self.assertEqual(SamplingModel(model).generate(do_sample=False), SAMPLING)
        self.assertEqual(model.generate(do_sample=False), {"do_sample": False})

    def test_cap_and_inference_only_boundary(self):
        plan = {
            "initiative": "I12",
            "authorization": "USER PRE-APPROVED v20.6",
            "hard_wall_seconds": 10800,
            "training": False,
        }
        self.assertEqual(probe_spec(plan), (10800, "v208_rejection.py"))
        for change in ({"training": True}, {"hard_wall_seconds": 10801}):
            with self.assertRaises(ValueError):
                probe_spec({**plan, **change})


if __name__ == "__main__":
    unittest.main()

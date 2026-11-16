import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v20_train_core import fit_recipe
from v208_fit import approved_recipe, epoch_one_gate, summarize_teacher


class V208FitTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{"id": str(i)} for i in range(100)]
        self.config = {
            "authorization": "USER-APPROVED v20.8",
            "fit_arm": "F1",
            "variant": "G0-B",
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "parallelism": "single",
            "supervision": "all",
            "compact_json": False,
            "epochs": 10,
            "hard_wall_seconds": 21600,
            "learning_rate": 2e-4,
            "source_ids": [r["id"] for r in self.rows],
            "excluded_ancestry": ["heldout"],
        }

    def test_user_authorized_curve_keeps_coverage_and_bounded_recipe(self):
        self.assertEqual(fit_recipe(self.config, self.rows)["epochs"], 10)
        for key, value in [
            ("parallelism", "ddp2"),
            ("compact_json", True),
            ("supervision", "current"),
            ("hard_wall_seconds", 21601),
            ("epochs", 15),
            ("variant", "G0-A"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                approved_recipe(dict(self.config, **{key: value}), self.rows)
        with self.assertRaises(ValueError):
            approved_recipe(self.config, self.rows[:-1])
        rows = copy.deepcopy(self.rows)
        rows[0]["parent_id"] = "heldout"
        with self.assertRaises(ValueError):
            approved_recipe(self.config, rows)

    def test_g1_exception_does_not_forge_g0_pass_and_requires_stop(self):
        c = dict(
            self.config,
            fit_arm="G1-B",
            variant="G1",
            epochs=3,
            hard_wall_seconds=43200,
            epoch_one_gate={
                "h150_minimum": 45,
                "a152_execution_errors_maximum": 0,
                "scoring": "local-only",
                "stop_after_epoch": 1,
            },
        )
        self.assertTrue(fit_recipe(c, self.rows)["epoch_checkpoints"])
        c["epoch_one_gate"]["stop_after_epoch"] = 2
        with self.assertRaises(ValueError):
            fit_recipe(c, self.rows)

    def test_exact_early_stop_boundary_and_incomplete_panels(self):
        h, a = (
            {"complete": True, "score": 45},
            {"complete": True, "execution_errors": 0},
        )
        self.assertEqual(epoch_one_gate(h, a), "CONTINUE")
        self.assertEqual(epoch_one_gate(dict(h, score=44.999), a), "STOP")
        self.assertEqual(epoch_one_gate(h, dict(a, execution_errors=1)), "STOP")
        self.assertEqual(epoch_one_gate(dict(h, complete=False), a), "INCOMPLETE_STOP")

    def test_incomplete_teacher_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "trace.jsonl"
            p.write_text(
                json.dumps({"teacher_forced": [{"exact_action": True}]}) + "\n"
            )
            result = summarize_teacher(p)
            self.assertFalse(result["complete"])
            self.assertEqual(result["targets"], 1)
            self.assertEqual(result["exact_percent"], 100)


if __name__ == "__main__":
    unittest.main()

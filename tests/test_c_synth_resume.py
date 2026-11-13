"""Resume preserves validated rows, seed identity and unfinished contrast groups."""

import copy
import importlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


class ResumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        if not (root / "outputs/handoff/v22/synth/pack-v1/synthlib.py").exists():
            raise unittest.SkipTest("Optional C pack absent")
        cls.g = importlib.import_module("c_generate_synth")
        cls.s = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.s.banks_at(root / "work/c-synth/banks")
        cls.templates = cls.g.blueprints(cls.g.CATALOG)

    def row(self, suffix, family, seed):
        return self.s.make_row(
            self.g.CATALOG,
            self.banks,
            "grocery",
            family,
            f"syn-c-c99-{suffix:06d}",
            seed,
            self.templates,
            paired=True,
        )

    def restore(self, rows, plan):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.jsonl"
            self.g.checkpoint(path, rows)
            args = SimpleNamespace(batch="c99", seed=2700000, offset=0)
            return self.g.restore_checkpoint(path, args, plan)

    def test_rows_and_unused_contrast_survive_without_reusing_ids(self):
        ask = self.row(7, "ask", 2700007)
        ask["meta"]["contrast_group"] = "contrast-unfinished"
        lookup = self.row(42, "lookup_act", 2700042)
        rows = [ask, lookup]
        retained, attempt, pending = self.restore(rows, ["ask", "lookup_act", "single"])
        self.assertEqual(retained, rows)
        self.assertEqual(attempt, 43)
        self.assertEqual(
            pending,
            [{"app": "grocery", "seed": 2700007, "group": "contrast-unfinished"}],
        )

    def test_completed_contrast_is_not_requeued(self):
        rows = [self.row(7, "ask", 2700007), self.row(42, "lookup_act", 2700007)]
        for row in rows:
            row["meta"]["contrast_group"] = "contrast-completed"
        _, _, pending = self.restore(rows, ["ask", "lookup_act", "single"])
        self.assertEqual(pending, [])

    def test_ambiguous_search_keeps_shared_fixture_identity_on_resume(self):
        row = self.row(7, "ask", 2700007)
        row["meta"].update(
            contrast_group="contrast-ambiguous",
            candidate_choice=True,
            fixture_source_id=row["id"],
        )
        _, _, pending = self.restore([row], ["ask", "lookup_act"])
        self.assertEqual(pending[0]["kind"], "candidate_choice")
        self.assertEqual(pending[0]["fixture_id"], row["id"])

    def test_foreign_seed_namespace_duplicate_and_family_fail_closed(self):
        original = self.row(7, "ask", 2700007)
        for key, value in (
            ("id", "syn-c-c98-000007"),
            ("seed", 1),
            ("family", "single"),
        ):
            row = copy.deepcopy(original)
            (row if key == "id" else row["meta"])[key] = value
            with self.assertRaises(ValueError):
                self.restore([row], ["ask", "single"])
        with self.assertRaises(ValueError):
            self.restore([original, original], ["ask", "ask", "single"])

    def test_invalid_replay_cannot_be_restored(self):
        row = self.row(7, "lookup_act", 2700007)
        row["state_hash_final"] = "invalid-checkpoint-hash"
        with self.assertRaises(ValueError):
            self.restore([row], ["lookup_act", "single"])


if __name__ == "__main__":
    unittest.main()

import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

from v26a_score import checked_collection, pilot_gate

from lifemate.run_io import atomic_json


class G1PilotScoreTests(unittest.TestCase):
    def reports(self):
        parent = {
            "status": "MEASURED",
            "samples": 152,
            "stack": {"controller": {"date_table": True}},
            "plan_sha256": "parent",
            "value": 70.0,
            "empty": 4,
            "job": "parent",
        }
        child = {
            **copy.deepcopy(parent),
            "plan_sha256": "child",
            "parent_plan_sha256": "parent",
            "mode": "pilot",
            "value": 69.0,
            "empty": 6,
            "job": "child",
            "training_sha256": "approved",
            "sources_seen": 360,
        }
        return child, parent

    def test_exact_score_and_empty_boundaries_and_failures(self):
        child, parent = self.reports()
        self.assertEqual(pilot_gate(child, parent)["verdict"], "PASS")
        self.assertEqual(
            pilot_gate({**child, "value": 68.999}, parent)["verdict"], "FAIL"
        )
        self.assertEqual(pilot_gate({**child, "empty": 7}, parent)["verdict"], "FAIL")

    def test_unmatched_or_incomplete_parent_cannot_authorize_continuation(self):
        child, parent = self.reports()
        for change in (
            {"status": "INCOMPLETE"},
            {"samples": 151},
            {"plan_sha256": "different"},
            {"stack": {"controller": {"date_table": False}}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                pilot_gate(child, {**parent, **change})
        for value in (float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                pilot_gate({**child, "value": value}, parent)

    def test_collection_integrity_and_terminal_status_are_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = b"invented output"
            (root / "output.json").write_bytes(raw)
            receipt = {
                "job": "fixture",
                "remote_status": "COMPLETE",
                "files_sha256": {"output.json": hashlib.sha256(raw).hexdigest()},
            }
            atomic_json(root / "collection.json", receipt)
            checked_collection(root, "fixture")
            (root / "output.json").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                checked_collection(root, "fixture")
            receipt["remote_status"] = "ERROR"
            atomic_json(root / "collection.json", receipt)
            with self.assertRaises(ValueError):
                checked_collection(root, "fixture")


if __name__ == "__main__":
    unittest.main()

import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_continue import continuation
from v22_training import fingerprint, sha

from lifemate.run_io import atomic_json


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.plan = {
            "job": "first-segment",
            "smoke": False,
            "config": {
                "arm": {"epochs": 3, "time_cap_hours": 22},
                "pool_pins": {"GOLD_DEV": "pinned-pool"},
                "planned_updates": 900,
            },
            "files": {"scripts/v22_worker.py": "retained-code"},
        }
        config = self.plan["config"]
        state = {
            "epoch": 1,
            "cursor": 30,
            "sources_seen": 1208,
            "fingerprint": fingerprint(config["arm"], config["pool_pins"]),
        }
        atomic_json(self.root / "fit/latest.json", {**state, "checkpoint": "latest"})
        self.checkpoint = self.root / "fit/checkpoints/latest"
        atomic_json(self.checkpoint / "training.json", {"state": state})
        self.receipt = {
            "fingerprint": state["fingerprint"],
            "next_position": {k: state[k] for k in ("epoch", "cursor", "sources_seen")},
            "files_sha256": {"training.json": sha(self.checkpoint / "training.json")},
        }
        atomic_json(self.checkpoint / "resume-receipt.json", self.receipt)
        atomic_json(self.root / "wall-result.json", {"elapsed_seconds": 39500})

    def test_continuation_preserves_schedule_data_cursor_and_prior_budget(self):
        original = copy.deepcopy(self.plan)
        result = continuation(self.plan, self.root, "second-segment")
        self.assertEqual(self.plan, original)
        self.assertEqual(result["files"], original["files"])
        self.assertEqual(result["config"]["pool_pins"], {"GOLD_DEV": "pinned-pool"})
        self.assertEqual(result["config"]["planned_updates"], 900)
        self.assertEqual(result["config"]["charged_seconds"], 39500)
        self.assertEqual(result["resume"]["next_position"]["cursor"], 30)
        self.assertEqual(result["hard_wall_seconds"], 39600)
        self.plan["config"]["charged_seconds"] = 39000
        self.assertEqual(
            continuation(self.plan, self.root, "last-segment")["hard_wall_seconds"],
            700,
        )
        self.plan["config"]["charged_seconds"] = 40000
        with self.assertRaisesRegex(ValueError, "time cap"):
            continuation(self.plan, self.root, "over-budget")

    def test_cursor_tampering_cannot_restart_or_skip_sources(self):
        path = self.root / "fit/latest.json"
        latest = json.loads(path.read_text())
        latest["cursor"] = 0
        atomic_json(path, latest)
        with self.assertRaisesRegex(ValueError, "cursor"):
            continuation(self.plan, self.root, "repeated-sources")

    def test_collapse_history_survives_notebook_boundaries(self):
        self.plan["config"]["prior_probes"] = [
            {"complete": True, "value": 80, "timeouts": 0, "sources_seen": 0},
            {"complete": True, "value": 40, "timeouts": 0, "sources_seen": 480},
        ]
        atomic_json(
            self.root / "fit/evaluation/c00000960/H20.summary.json",
            {"complete": True, "value": 40, "timeouts": 0, "sources_seen": 960},
        )
        with self.assertRaisesRegex(ValueError, "probe stop"):
            continuation(self.plan, self.root, "closed-arm")


if __name__ == "__main__":
    unittest.main()

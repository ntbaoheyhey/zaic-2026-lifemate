import base64
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_continue import continuation, prepare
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

    def test_shared_input_can_prepare_the_next_segment_without_old_staging(self):
        worker = b"pass\n"
        payloads = {"scripts/v22_worker.py": worker, "pools/GOLD_DEV.jsonl": b"{}\n"}
        self.plan.update(
            authorization="USER-APPROVED v22-A",
            training=True,
            hard_wall_seconds=39600,
            files={k: base64.b64encode(v).decode() for k, v in payloads.items()},
            pins={k: hashlib.sha256(v).hexdigest() for k, v in payloads.items()},
        )
        assets = self.root / "shared"
        shared = externalize(self.plan, assets)
        path = self.root / "parent-plan.json"
        atomic_json(path, shared)
        output = self.root / "second-segment"
        result = prepare(path, self.root, output)
        self.assertTrue(result["passed"])
        self.assertFalse(result["weights_downloaded"])
        following = json.loads((output / "plan.local.json").read_text())
        self.assertEqual(following["external_assets"], shared["external_assets"])
        self.assertEqual(expand_assets(following, assets)["files"], self.plan["files"])
        self.assertEqual((output / "input/v22-worker.py").read_bytes(), worker)
        self.assertEqual(following["resume"]["next_position"]["cursor"], 30)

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

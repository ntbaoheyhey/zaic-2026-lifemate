import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from kaggle_claims import edit_claims, eligible_accounts


class KaggleClaimTests(unittest.TestCase):
    def test_locked_atomic_update_preserves_other_session_and_aborts_on_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "kaggle-claims.json"
            original = {"schema_version": 1, "claims": [{"session": "A"}]}
            path.write_text(json.dumps(original))
            with edit_claims(path) as document:
                with self.assertRaises(TimeoutError), edit_claims(path, timeout=0):
                    self.fail("Concurrent mutation entered the lock")
                document["claims"].append({"session": "B"})
            saved = json.loads(path.read_text())
            self.assertEqual(saved["claims"], [{"session": "A"}, {"session": "B"}])
            with self.assertRaises(ValueError), edit_claims(path) as document:
                document["claims"].clear()
                raise ValueError("abort")
            self.assertEqual(json.loads(path.read_text()), saved)
            self.assertFalse(path.with_name("kaggle-claims.lockdir").exists())

    def test_stale_lock_is_removed_and_recorded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "kaggle-claims.json"
            lock = path.with_name("kaggle-claims.lockdir")
            lock.mkdir()
            old = time.time() - 601
            os.utime(lock, (old, old))
            report = Path(folder) / "handoff.md"
            with edit_claims(path, handoff=report) as document:
                self.assertEqual(document["claims"], [])
            self.assertIn("quá10 phút", report.read_text())

    def test_quota_order_reserve_unavailable_and_session_limit(self):
        observations = {
            "acc1": {
                "inventory_idle": True,
                "gpu_verified": True,
                "gpu_hours_remaining": 20,
            },
            "acc6": {
                "inventory_idle": True,
                "gpu_verified": True,
                "gpu_hours_remaining": 30,
            },
            "acc8": {
                "inventory_idle": True,
                "gpu_verified": True,
                "gpu_hours_remaining": 29,
            },
        }
        estimates = {account: 2 for account in observations}
        document = {
            "claims": [{"account": "acc6", "session": "C", "status": "unavailable"}]
        }
        self.assertEqual(
            eligible_accounts(document, "B", estimates, observations), ["acc8", "acc1"]
        )
        observations["acc1"]["gpu_hours_remaining"] = 4.99
        self.assertEqual(
            eligible_accounts(document, "B", estimates, observations), ["acc8"]
        )
        document["claims"] += [
            {"account": a, "session": "B", "status": "running"}
            for a in ["acc2", "acc3", "acc4"]
        ]
        self.assertEqual(eligible_accounts(document, "B", estimates, observations), [])

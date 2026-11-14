import json
import os
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from kaggle_claims import (
    edit_claims,
    eligible_accounts,
    gpu_batch_limit,
    inventory_jobs,
    mark_overlap,
    observe_remote_status,
    quota_usage,
    remaining_claim_hours,
)


class KaggleClaimTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.concurrency_path = Path(folder.name) / "concurrency.json"

    def eligible(self, *args, **kwargs):
        return eligible_accounts(
            *args, concurrency_path=self.concurrency_path, **kwargs
        )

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

    def test_quota_order_reserve_and_unavailable_accounts(self):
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
            self.eligible(document, "B", estimates, observations), ["acc8", "acc1"]
        )
        observations["acc1"]["gpu_hours_remaining"] = 2.99
        self.assertEqual(
            self.eligible(document, "B", estimates, observations), ["acc8"]
        )

    def test_more_than_four_jobs_preserve_per_account_readiness_checks(self):
        observations = {
            f"acc{i}": {
                "inventory_idle": True,
                "gpu_verified": True,
                "gpu_hours_remaining": 30 - i,
            }
            for i in range(1, 22)
        }
        observations["acc7"]["inventory_idle"] = False
        observations["acc8"]["gpu_verified"] = False
        observations["acc9"]["gpu_hours_remaining"] = 2.99
        estimates = {account: 2 for account in observations}
        for session in ("R", "B", "V20"):
            with self.subTest(session=session):
                document = {
                    "claims": [
                        {"account": f"acc{i}", "session": session, "status": "running"}
                        for i in range(1, 6)
                    ]
                    + [
                        {"account": "acc6", "session": "other", "status": "claimed"},
                        {
                            "account": "acc10",
                            "session": session,
                            "status": "unavailable",
                        },
                    ]
                }
                self.assertEqual(
                    self.eligible(document, session, estimates, observations),
                    [f"acc{i}" for i in range(11, 22)],
                )
                for account in (
                    "acc11",
                    "acc12",
                    "acc13",
                    "acc14",
                    "acc15",
                    "acc16",
                    "acc17",
                    "acc18",
                    "acc19",
                    "acc20",
                    "acc21",
                ):
                    document["claims"].append(
                        {"account": account, "session": session, "status": "claimed"}
                    )
                self.assertEqual(
                    self.eligible(document, session, estimates, observations), []
                )

    def test_two_sessions_require_measured_limit_live_inventory_and_combined_quota(
        self,
    ):
        at = datetime(2026, 11, 14, 12, tzinfo=timezone.utc)
        claim = {
            "account": "acc1",
            "session": "B",
            "status": "running",
            "job": "first",
            "expected_end": (at + timedelta(hours=2)).isoformat(),
        }
        document = {"claims": [claim]}
        estimates = {"acc1": 1.5}
        observations = {
            "acc1": {
                "gpu_hours_remaining": 4.5,
                "gpu_verified": True,
                "inventory_verified": True,
                "inventory_active_jobs": ["first"],
            }
        }
        self.assertEqual(
            self.eligible(document, "B", estimates, observations, at=at), []
        )
        self.concurrency_path.write_text(json.dumps({"gpu_batch_concurrent": 2}))
        self.assertEqual(
            self.eligible(document, "B", estimates, observations, at=at), ["acc1"]
        )
        observations["acc1"]["gpu_hours_remaining"] = 4.499999
        self.assertEqual(
            self.eligible(document, "B", estimates, observations, at=at), []
        )
        observations["acc1"]["gpu_hours_remaining"] = 4.5
        observations["acc1"]["inventory_active_jobs"].append("unclaimed")
        self.assertEqual(
            self.eligible(document, "B", estimates, observations, at=at), []
        )
        observations["acc1"]["inventory_active_jobs"] = ["first", "second"]
        document["claims"].append({**claim, "job": "second"})
        self.assertEqual(
            self.eligible(document, "B", estimates, observations, at=at), []
        )

    def test_invalid_receipt_cannot_enable_concurrency(self):
        self.assertEqual(gpu_batch_limit(self.concurrency_path), 1)
        for value in (None, True, "2", 0, 3):
            self.concurrency_path.write_text(
                json.dumps({"gpu_batch_concurrent": value})
            )
            with self.assertRaises(ValueError):
                gpu_batch_limit(self.concurrency_path)

    def test_queue_time_does_not_spend_the_registered_runtime_budget(self):
        at = datetime(2026, 11, 14, 12, tzinfo=timezone.utc)
        claim = {
            "account": "acc1", "session": "B", "status": "running",
            "job": "queued", "gpu_hours_estimate": 2,
            "expected_end": (at - timedelta(minutes=10)).isoformat(),
        }
        document = {"claims": [claim]}
        observations = {"acc1": {
            "gpu_hours_remaining": 4.5, "gpu_verified": True,
            "inventory_verified": True, "inventory_active_jobs": ["queued"],
        }}
        self.concurrency_path.write_text(json.dumps({"gpu_batch_concurrent": 2}))
        for status in (None, "QUEUED"):
            claim["last_remote_status"] = status
            self.assertEqual(remaining_claim_hours(claim, at=at), 2)
            self.assertEqual(
                self.eligible(document, "B", {"acc1": 2}, observations, at=at), []
            )
        observe_remote_status(claim, "RUNNING", at=at)
        later = at + timedelta(hours=0.5)
        observe_remote_status(claim, "RUNNING", at=later)
        self.assertEqual(claim["first_running_observed_at"], at.isoformat())
        self.assertEqual(claim["expected_end"], (at + timedelta(hours=2)).isoformat())
        self.assertEqual(remaining_claim_hours(claim, at=later), 1.5)
        self.assertEqual(
            self.eligible(document, "B", {"acc1": 2}, observations, at=later),
            ["acc1"],
        )

    def test_remaining_budget_requires_known_timezone_or_conservative_estimate(self):
        at = datetime(2026, 11, 14, 12, tzinfo=timezone.utc)
        self.assertEqual(remaining_claim_hours({"gpu_hours_estimate": 3}, at=at), 3)
        self.assertEqual(remaining_claim_hours({"gpu_enabled": False}, at=at), 0)
        with self.assertRaises(ValueError):
            remaining_claim_hours({"expected_end": "2026-11-14T13:00:00"}, at=at)
        self.assertEqual(remaining_claim_hours({}, at=at), float("inf"))

    def test_shared_quota_delta_is_never_reported_as_individual_job_usage(self):
        claim = {"quota_at_claim": 10}
        self.assertEqual(quota_usage(claim, 8)["gpu_hours_actual"], 2)
        self.assertIsNone(quota_usage(claim, 30)["gpu_hours_actual"])
        shared = quota_usage({**claim, "overlap_jobs": ["other"]}, 8)
        self.assertEqual(shared["account_quota_hours_delta"], 2)
        self.assertIsNone(shared["gpu_hours_actual"])
        self.assertIsNone(shared["physical_gpu_hours_actual"])

    def test_live_inventory_rejects_unknown_stale_or_other_lane_jobs(self):
        first = {
            "account": "acc1",
            "job": "first",
            "kernel_slug": "owner/first",
            "session": "B",
            "status": "running",
        }
        document = {"claims": [first]}
        self.assertEqual(
            inventory_jobs(document, "acc1", ["owner/first"], sessions={"B"}),
            ["first"],
        )
        for refs in ([], ["owner/first", "owner/unknown"]):
            with self.assertRaises(ValueError):
                inventory_jobs(document, "acc1", refs, sessions={"B"})
        with self.assertRaises(ValueError):
            inventory_jobs(document, "acc1", ["owner/first"], sessions={"other"})
        second = {**first, "job": "second"}
        mark_overlap(document, second)
        self.assertEqual(first["overlap_jobs"], ["second"])
        self.assertEqual(second["overlap_jobs"], ["first"])

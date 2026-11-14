import json
import os
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

from kaggle_claims import edit_claims, eligible_accounts, remaining_claim_hours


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
            eligible_accounts(document, "B", estimates, observations), ["acc8", "acc1"]
        )
        observations["acc1"]["gpu_hours_remaining"] = 2.99
        self.assertEqual(
            eligible_accounts(document, "B", estimates, observations), ["acc8"]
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
                    eligible_accounts(document, session, estimates, observations),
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
                    eligible_accounts(document, session, estimates, observations), []
                )

    def test_symlink_uses_the_shared_lock_and_preserves_link(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shared = root / "shared" / "kaggle-claims.json"
            shared.parent.mkdir()
            shared.write_text('{"schema_version": 1, "claims": []}')
            alias = root / "kaggle-claims.json"
            alias.symlink_to(shared)
            with (
                edit_claims(shared),
                self.assertRaises(TimeoutError),
                edit_claims(alias, timeout=0),
            ):
                self.fail("Symlink bypassed shared lock")
            with edit_claims(alias) as document:
                document["claims"].append({"session": "D"})
            self.assertTrue(alias.is_symlink())
            self.assertEqual(
                json.loads(shared.read_text())["claims"], [{"session": "D"}]
            )

    def test_second_own_job_needs_measured_capacity_inventory_and_total_quota(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "concurrency.json"
            document = {
                "claims": [
                    {
                        "account": "acc7",
                        "session": "V25D",
                        "status": "running",
                        "job": "own",
                        "remaining_gpu_hours_estimate": 3,
                    }
                ]
            }
            evidence = {
                "acc7": {
                    "gpu_verified": True,
                    "gpu_hours_remaining": 6,
                    "inventory_verified": True,
                    "active_jobs": ["own"],
                }
            }

            def check():
                return eligible_accounts(
                    document, "V25D", {"acc7": 2}, evidence, concurrency_path=path
                )

            self.assertEqual(check(), [])
            path.write_text('{"gpu_batch_concurrent": 2}')
            self.assertEqual(check(), ["acc7"])
            evidence["acc7"]["gpu_hours_remaining"] = 5.99
            self.assertEqual(check(), [])
            evidence["acc7"]["gpu_hours_remaining"] = 20
            evidence["acc7"]["active_jobs"].append("unclaimed")
            self.assertEqual(check(), [])
            evidence["acc7"]["active_jobs"] = ["own"]
            document["claims"][0]["session"] = "A"
            self.assertEqual(check(), [])
            document["claims"][0]["session"] = "V25D"
            document["claims"].append(dict(document["claims"][0]))
            self.assertEqual(check(), [])

    def test_remaining_budget_prorates_but_does_not_free_overdue_jobs(self):
        claim = {
            "gpu_hours_estimate": 8,
            "submitted_at": "2026-11-14T10:00:00+00:00",
            "expected_end": "2026-11-14T14:00:00+00:00",
        }
        self.assertEqual(
            remaining_claim_hours(
                claim, datetime(2026, 11, 14, 12, tzinfo=timezone.utc)
            ),
            4,
        )
        self.assertEqual(
            remaining_claim_hours(
                claim, datetime(2026, 11, 14, 15, tzinfo=timezone.utc)
            ),
            8,
        )
        self.assertEqual(
            remaining_claim_hours({}, datetime.now(timezone.utc)), float("inf")
        )

import json
import os
import tempfile
import time
import unittest
from contextlib import nullcontext
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from kaggle_claims import (
    concurrency_limit,
    edit_claims,
    eligible_accounts,
    live_admission,
    observe_remote_status,
    remaining_claim_hours,
)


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


class ConcurrentClaimTests(unittest.TestCase):
    def test_v27_adopts_only_named_predecessors_without_weakening_quota(self):
        def admitted():
            return eligible_accounts(
                self.document,
                "V27",
                {"acc3": 3.0},
                {"acc3": self.observation},
                concurrency_path=self.receipt,
            )

        for session in ("V26A", "V26B", "V26D", "V27"):
            self.claim["session"] = session
            self.assertEqual(admitted(), ["acc3"])
        self.observation["gpu_hours_remaining"] = 5.999
        self.assertEqual(admitted(), [])
        self.observation["gpu_hours_remaining"] = 6.0
        for session in ("V25D", "V26C", "other"):
            self.claim["session"] = session
            self.assertEqual(admitted(), [])
        self.assertEqual(
            eligible_accounts(
                {"claims": []},
                "V27",
                {"acc13": 1},
                {
                    "acc13": {
                        "gpu_verified": True,
                        "inventory_idle": True,
                        "gpu_hours_remaining": 30,
                    }
                },
                concurrency_path=self.receipt,
            ),
            [],
        )

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.receipt = Path(self.folder.name) / "kaggle-concurrency.json"
        self.receipt.write_text('{"gpu_batch_concurrent": 2}')
        self.claim = {
            "account": "acc3",
            "session": "V23A",
            "job": "existing",
            "status": "running",
            "expected_end": "2026-11-14T18:00:00+07:00",
            "gpu_hours_estimate": 2.0,
            "first_running_observed_at": "2026-11-14T16:00:00+07:00",
        }
        self.document = {"claims": [self.claim]}
        self.observation = {
            "gpu_verified": True,
            "inventory_idle": False,
            "inventory_gpu_jobs": ["existing"],
            "gpu_hours_remaining": 6.0,
            "observed_at": "2026-11-14T16:00:00+07:00",
            "next_deadline": "2026-11-14T19:00:00+07:00",
        }

    def eligible(self):
        return eligible_accounts(
            self.document,
            "V24A",
            {"acc3": 3.0},
            {"acc3": self.observation},
            concurrency_path=self.receipt,
        )

    def test_second_owned_session_requires_measured_limit_and_aggregate_quota(self):
        self.assertEqual(self.eligible(), ["acc3"])
        self.observation["gpu_hours_remaining"] = 5.999
        self.assertEqual(self.eligible(), [])
        self.observation["gpu_hours_remaining"] = 6
        self.receipt.unlink()
        self.assertEqual(concurrency_limit(self.receipt), 1)
        self.assertEqual(self.eligible(), [])
        for payload in (
            "{}",
            '{"gpu_batch_concurrent": "2"}',
            '{"gpu_batch_concurrent": 3}',
            "invalid",
            "[]",
        ):
            self.receipt.write_text(payload)
            self.assertEqual(self.eligible(), [])

    def test_unknown_gpu_foreign_claim_or_third_session_blocks(self):
        self.observation["inventory_gpu_jobs"] = ["unknown"]
        self.assertEqual(self.eligible(), [])
        self.observation["inventory_gpu_jobs"] = ["existing"]
        self.claim["session"] = "V25D"
        self.assertEqual(self.eligible(), [])
        self.claim["session"] = "V23A"
        self.document["claims"].append({**self.claim, "job": "second"})
        self.assertEqual(self.eligible(), [])

    def test_queue_age_does_not_reduce_runtime_quota_or_finish_bound(self):
        self.claim.pop("first_running_observed_at")
        self.claim.update(
            gpu_hours_estimate=4.0,
            last_remote_status="QUEUED",
            expected_end="2026-11-14T16:30:00+07:00",
        )
        at = datetime.fromisoformat(self.observation["observed_at"])
        self.assertEqual(remaining_claim_hours(self.claim, at=at), 4.0)
        self.assertEqual(self.eligible(), [])
        self.observation["gpu_hours_remaining"] = 8.0
        self.assertEqual(self.eligible(), [])  # Runtime still exceeds the deadline.
        self.observation["next_deadline"] = "2026-11-14T20:00:00+07:00"
        self.assertEqual(self.eligible(), ["acc3"])
        observe_remote_status(self.claim, "RUNNING", at=at)
        later = at + timedelta(minutes=30)
        observe_remote_status(self.claim, "RUNNING", at=later)
        self.assertEqual(self.claim["first_running_observed_at"], at.isoformat())
        self.assertEqual(self.claim["expected_end"], "2026-11-14T20:00:00+07:00")
        self.assertEqual(remaining_claim_hours(self.claim, at=later), 3.5)
        self.claim.pop("first_running_observed_at")
        self.assertEqual(remaining_claim_hours(self.claim, at=later), 4.0)

    def test_deadlines_missing_or_overdue_work_cannot_be_overbooked(self):
        for end in (
            None,
            "2026-11-14T15:59:00+07:00",
            "2026-11-14T20:00:00+07:00",
            "2026-11-14T18:00:00",
        ):
            self.claim["expected_end"] = end
            self.assertEqual(self.eligible(), [])
        self.claim["expected_end"] = "2026-11-14T18:00:00+07:00"
        self.observation["next_deadline"] = "2026-11-14T18:59:59+07:00"
        self.assertEqual(self.eligible(), [])

    def test_sealed_calendar_deadline_caps_queue_reservation_and_observed_end(self):
        self.claim.pop("first_running_observed_at")
        self.claim.update(
            gpu_hours_estimate=9.0,
            last_remote_status="QUEUED",
            finish_by="2026-11-14T18:00:00+07:00",
        )
        at = datetime.fromisoformat(self.observation["observed_at"])
        self.assertEqual(remaining_claim_hours(self.claim, at=at), 2.0)
        self.assertEqual(self.eligible(), ["acc3"])
        observe_remote_status(self.claim, "RUNNING", at=at + timedelta(minutes=30))
        self.assertEqual(self.claim["expected_end"], self.claim["finish_by"])
        self.assertEqual(
            remaining_claim_hours(self.claim, at=at + timedelta(hours=1)), 1
        )
        self.assertEqual(
            remaining_claim_hours(self.claim, at=at + timedelta(hours=3)), 0
        )

    def test_handed_off_or_promised_account_cannot_be_reused(self):
        handoff = self.receipt.parent / "v22/A2D.json"
        handoff.parent.mkdir()
        for key in ("released_to_D", "pending_releases"):
            handoff.write_text(json.dumps({key: [{"account": "acc3"}]}))
            self.assertEqual(self.eligible(), [])

    def live_fixture(self):
        stamp = datetime.now().astimezone()
        self.claim.update(
            kernel_slug="owner/existing",
            expected_end=(stamp + timedelta(hours=1)).isoformat(),
            gpu_hours_estimate=1.0,
            first_running_observed_at=stamp.isoformat(),
        )
        api = Mock()
        api.kernels_list.return_value = [
            SimpleNamespace(ref="owner/existing"),
            SimpleNamespace(ref="owner/cpu"),
        ]
        api.kernels_status.return_value = SimpleNamespace(status="RUNNING")
        api.build_kaggle_client.side_effect = lambda: nullcontext(None)
        quota = Mock(
            total_time_allowed=timedelta(hours=10),
            time_used=timedelta(hours=3),
            time_reserved=timedelta(hours=2),
        )
        quota.to_dict.return_value = {}
        api.quota_view.return_value = SimpleNamespace(gpu_quota=quota)
        metadata = lambda client, row: {"enableGpu": row["ref"] == "owner/existing"}
        return api, metadata, (stamp + timedelta(hours=3)).isoformat()

    def test_live_second_session_accepts_reserved_quota_and_preserves_cpu(self):
        api, metadata, deadline = self.live_fixture()
        result = live_admission(
            api,
            metadata,
            self.document,
            "V24A",
            "acc3",
            1,
            next_deadline=deadline,
            concurrency_path=self.receipt,
        )
        self.assertEqual(result["inventory_gpu_jobs"], ["existing"])
        self.assertEqual(result["gpu_hours_remaining"], 5)
        self.assertTrue(result["kernels"][1]["preserved_cpu_only"])
        self.receipt.unlink()
        with self.assertRaisesRegex(ValueError, "admission"):
            live_admission(
                api,
                metadata,
                self.document,
                "V24A",
                "acc3",
                1,
                next_deadline=deadline,
                concurrency_path=self.receipt,
            )

    def test_live_unknown_gpu_missing_deadline_and_orphan_reservation_block(self):
        api, metadata, deadline = self.live_fixture()
        with self.assertRaisesRegex(ValueError, "admission"):
            live_admission(
                api,
                metadata,
                self.document,
                "V24A",
                "acc3",
                1,
                concurrency_path=self.receipt,
            )

        with self.assertRaisesRegex(ValueError, "unique active claim"):
            live_admission(
                api,
                metadata,
                {"claims": []},
                "V24A",
                "acc3",
                1,
                next_deadline=deadline,
                concurrency_path=self.receipt,
            )
        api.kernels_list.return_value = []
        with self.assertRaisesRegex(ValueError, "admission"):
            live_admission(
                api,
                metadata,
                {"claims": []},
                "V24A",
                "acc3",
                1,
                next_deadline=deadline,
                concurrency_path=self.receipt,
            )

    def test_live_rate_limit_retries_read_then_checks_inventory(self):
        api, metadata, deadline = self.live_fixture()
        error = RuntimeError("rate limited")
        error.response = SimpleNamespace(status_code=429, headers={"Retry-After": "12"})
        api.kernels_status.side_effect = [
            error,
            SimpleNamespace(status="RUNNING"),
            SimpleNamespace(status="RUNNING"),
        ]
        with patch("kaggle_claims.time.sleep") as sleep:
            result = live_admission(
                api,
                metadata,
                self.document,
                "V24A",
                "acc3",
                1,
                next_deadline=deadline,
                concurrency_path=self.receipt,
            )
        sleep.assert_called_once_with(12)
        self.assertEqual(result["inventory_gpu_jobs"], ["existing"])
        self.assertEqual(api.kernels_status.call_count, 3)

    def test_live_rate_limit_exhaustion_or_long_delay_blocks_admission(self):
        for retry_after, calls in [("0", 4), ("300", 1)]:
            api, metadata, deadline = self.live_fixture()
            error = RuntimeError("rate limited")
            error.response = SimpleNamespace(
                status_code=429, headers={"Retry-After": retry_after}
            )
            api.kernels_status.side_effect = error
            with patch("kaggle_claims.time.sleep"), self.assertRaises(RuntimeError):
                live_admission(
                    api,
                    metadata,
                    self.document,
                    "V24A",
                    "acc3",
                    1,
                    next_deadline=deadline,
                    concurrency_path=self.receipt,
                )
            self.assertEqual(api.kernels_status.call_count, calls)
            api.quota_view.assert_not_called()

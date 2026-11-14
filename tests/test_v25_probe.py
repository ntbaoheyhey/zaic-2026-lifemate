import copy
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from v25_probe import (
    AUTHORIZATION,
    CAP,
    JOBS,
    measured_overlap,
    probe_admission,
    quota_seconds,
)


class ControlledProbeTests(unittest.TestCase):
    def test_quota_keeps_whole_days_and_charges_reserved_time(self):
        quota = SimpleNamespace(
            time_used=timedelta(hours=9.5),
            time_reserved=timedelta(minutes=20),
            total_time_allowed=timedelta(hours=30),
        )
        result = quota_seconds(quota)
        self.assertEqual(result["total_time_allowed"], 108000)
        self.assertEqual(result["time_reserved"], 1200)
        self.assertAlmostEqual(result["remaining_hours"], 30 - 9.5 - 1 / 3)

    def setUp(self):
        self.now = datetime(2026, 11, 14, 10, tzinfo=timezone.utc)
        self.evidence = {
            "gpu_verified": True,
            "inventory_gpu_jobs": [],
            "inventory_idle": True,
            "observed_at": self.now.isoformat(),
            "next_deadline": (self.now + timedelta(minutes=20)).isoformat(),
            "gpu_hours_remaining": 2.0,
        }
        self.claim = {
            "account": "acc7",
            "session": "V25D",
            "job": JOBS[0],
            "authorization": AUTHORIZATION,
            "gpu_hours_estimate": CAP,
            "status": "running",
        }

    def test_only_the_two_authorized_jobs_may_use_the_exception(self):
        probe_admission({"claims": []}, self.evidence, JOBS[0])
        with self.assertRaises(ValueError):
            probe_admission({"claims": []}, self.evidence, "v25d-kb-seg01")
        with self.assertRaises(ValueError):
            probe_admission({"claims": []}, self.evidence, JOBS[1])
        evidence = {
            **self.evidence,
            "inventory_gpu_jobs": [JOBS[0]],
            "inventory_idle": False,
        }
        probe_admission({"claims": [self.claim]}, evidence, JOBS[1])

    def test_second_probe_rejects_other_work_even_when_inventory_matches(self):
        evidence = {
            **self.evidence,
            "inventory_gpu_jobs": [JOBS[0]],
            "inventory_idle": False,
        }
        for key, value in (
            ("session", "V25A"),
            ("authorization", "training"),
            ("gpu_hours_estimate", 2),
        ):
            claim = {**self.claim, key: value}
            with self.assertRaises(ValueError):
                probe_admission({"claims": [claim]}, evidence, JOBS[1])
        with self.assertRaises(ValueError):
            probe_admission({"claims": [self.claim, self.claim]}, evidence, JOBS[1])

    def test_quota_covers_both_queued_caps_and_one_hour_margin(self):
        evidence = {
            **self.evidence,
            "inventory_gpu_jobs": [JOBS[0]],
            "inventory_idle": False,
        }
        evidence["gpu_hours_remaining"] = 1 + 2 * CAP
        probe_admission({"claims": [self.claim]}, evidence, JOBS[1])
        evidence["gpu_hours_remaining"] -= 0.001
        with self.assertRaises(ValueError):
            probe_admission({"claims": [self.claim]}, evidence, JOBS[1])

    def test_deadline_and_unreconciled_reserved_quota_block_first_probe(self):
        for evidence in (
            {**self.evidence, "inventory_idle": False},
            {**self.evidence, "gpu_verified": False},
            {
                **self.evidence,
                "next_deadline": (self.now + timedelta(minutes=9)).isoformat(),
            },
        ):
            with self.assertRaises(ValueError):
                probe_admission({"claims": []}, evidence, JOBS[0])

    def records(self, delay):
        result = []
        for job, seconds in zip(JOBS, (0, delay), strict=True):
            start = self.now + timedelta(seconds=seconds)
            result.append(
                {
                    "start": {
                        "job": job,
                        "time": start.isoformat(),
                        "gpu_count": 2,
                        "devices": ["fixture0", "fixture1"],
                    },
                    "end": {
                        "job": job,
                        "time": (start + timedelta(seconds=240)).isoformat(),
                        "gpu_count": 2,
                        "elapsed_seconds": 240,
                    },
                }
            )
        return result

    def test_gpu_execution_overlap_proves_two_sessions(self):
        self.assertEqual(measured_overlap(self.records(30)), 210)
        self.assertEqual(measured_overlap(self.records(250)), 0)

    def test_missing_gpu_and_failed_probe_do_not_prove_capacity(self):
        records = self.records(30)
        for key, value in (("gpu_count", 0), ("devices", []), ("job", "other")):
            bad = copy.deepcopy(records)
            bad[1]["start"][key] = value
            with self.assertRaises(ValueError):
                measured_overlap(bad)
        with self.assertRaises(ValueError):
            measured_overlap(records[:1])


if __name__ == "__main__":
    unittest.main()

"""Reconcile terminal claims after an interrupted collection without redownloading."""

import copy
import tempfile
import unittest
from pathlib import Path

from v26a_kaggle import collect, load, record_observation, sha

from lifemate.run_io import atomic_json


class NoNetwork:
    def __getattr__(self, name):
        raise AssertionError("A cached terminal collection must not call " + name)


class CollectionRetryTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.job = "v26a-collected-fixture"
        self.claim = {
            "job": self.job,
            "account": "acc2",
            "session": "V26A",
            "kernel_slug": "fixture/zaic26-v26a-collected-fixture",
            "notebook_version": 1,
            "status": "running",
            "last_remote_status": "RUNNING",
        }
        self.other = {"job": "v26d-other", "session": "V26D", "status": "running"}
        self.claims = self.root / "outputs/handoff/kaggle-claims.json"
        atomic_json(
            self.claims, {"schema_version": 1, "claims": [self.claim, self.other]}
        )
        self.directory = self.root / "outputs/kaggle" / self.job / "collected"
        atomic_json(self.directory / "wall-result.json", {"exit_code": 0})
        self.receipt = {
            "job": self.job,
            "kernel_slug": self.claim["kernel_slug"],
            "notebook_version": 1,
            "remote_status": "COMPLETE",
            "weights_downloaded": False,
            "time": "2026-11-15T04:00:00+07:00",
            "quota_remaining_after": 12.5,
            "files_sha256": {
                "wall-result.json": sha(self.directory / "wall-result.json")
            },
        }
        atomic_json(self.directory / "collection.json", self.receipt)

    def test_cached_complete_receipt_closes_stale_claim_without_network(self):
        result = collect(self.root, self.job, NoNetwork())
        self.assertTrue(result["claim_reconciled"])
        self.assertEqual(result["status"], "ALREADY_COLLECTED")
        claims = load(self.claims)["claims"]
        self.assertEqual(claims[0]["status"], "done")
        self.assertEqual(claims[0]["last_remote_status"], "COMPLETE")
        self.assertEqual(claims[0]["collected_at"], self.receipt["time"])
        self.assertEqual(claims[1], self.other)
        self.assertFalse(self.claims.with_name("kaggle-claims.lockdir").exists())
        self.assertEqual(collect(self.root, self.job, NoNetwork()), result)

    def test_cached_error_is_failed_and_delayed_running_cannot_reopen_it(self):
        atomic_json(
            self.directory / "collection.json",
            self.receipt | {"remote_status": "ERROR"},
        )
        collect(self.root, self.job, NoNetwork())
        before = copy.deepcopy(load(self.claims)["claims"])
        self.assertEqual(before[0]["status"], "failed")
        record_observation(
            self.root,
            self.claim,
            {"job": self.job, "remote_status": "RUNNING", "time": self.receipt["time"]},
        )
        self.assertEqual(load(self.claims)["claims"], before)

    def test_wrong_job_version_or_nonterminal_receipt_cannot_close_claim(self):
        for change in (
            {"job": "v26a-another"},
            {"notebook_version": 2},
            {"kernel_slug": "another/kernel"},
            {"remote_status": "RUNNING"},
            {"weights_downloaded": True},
        ):
            atomic_json(self.directory / "collection.json", self.receipt | change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                collect(self.root, self.job, NoNetwork())
            self.assertEqual(load(self.claims)["claims"], [self.claim, self.other])

    def test_changed_or_escaping_evidence_is_rejected_before_claim_mutation(self):
        atomic_json(self.directory / "wall-result.json", {"exit_code": 1})
        with self.assertRaises(ValueError):
            collect(self.root, self.job, NoNetwork())
        outside = self.directory.parent / "outside.json"
        atomic_json(outside, {})
        atomic_json(
            self.directory / "collection.json",
            self.receipt | {"files_sha256": {"../outside.json": sha(outside)}},
        )
        with self.assertRaises(ValueError):
            collect(self.root, self.job, NoNetwork())
        self.assertEqual(load(self.claims)["claims"], [self.claim, self.other])


if __name__ == "__main__":
    unittest.main()

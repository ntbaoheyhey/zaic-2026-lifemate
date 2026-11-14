"""Retry collection must not admit a changed payload or unretired predecessor."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from v24_release_lineage import verify_corrected_lineage


class LineageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.jobs = self.root / "jobs"
        self.outputs = self.root / "outputs"
        correction = {"source_commit": "frozen", "qualified_release_sha256": "weights",
                      "jobs": [{"job": "job-01"}]}
        self.write(self.root / "source-correction.json", correction)
        correction_sha = self.sha(self.root / "source-correction.json")
        last_sha = None
        for attempt in (1, 2, 3):
            job = f"job-0{attempt}"
            plan = {"job": job, "source_commit": "frozen", "qualified_release_sha256": "weights",
                    "hard_wall_seconds": 14400, "physical_gpu_hour_cap": 8, "shard": 1}
            notebook = self.jobs / job / "kernel/notebook.ipynb"
            self.write(notebook, {"job": job, "payload": "unchanged"})
            digest = self.sha(notebook)
            pre = {"job": job, "source_commit": "frozen", "plan": plan,
                   "notebook_sha256": digest, "datasets": ["input"], "kernels": ["weights"]}
            if attempt > 1:
                parent = f"job-0{attempt - 1}"
                pre.update(attempt=attempt, retry_of=parent)
                retry = {**pre, "old_notebook_sha256": last_sha,
                         "source_correction_sha256": correction_sha,
                         "hard_wall_seconds": 14400, "physical_gpu_hour_cap": 8}
                filename = "paired-p1-retry-preparation.json" if attempt == 2 else "paired-p1-attempt3-preparation.json"
                self.write(self.root / filename, retry)
                self.write(self.outputs / parent / "collected/terminal.json", {
                    "job": parent, "source_commit": "frozen", "remote_status": "CANCEL_ACKNOWLEDGED",
                    "status": "CANCELLED_QUEUED_SESSION_COLLECTED", "pre_cancel_status": "QUEUED",
                    "notebook_version": 1})
            self.write(self.jobs / job / "cpu-preflight.json", pre)
            last_sha = digest

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    @staticmethod
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def verify(self, job="job-03"):
        return verify_corrected_lineage(job, self.root, self.jobs, self.outputs)

    def test_registered_and_bounded_retries(self):
        for attempt in (1, 2, 3):
            with self.subTest(attempt=attempt):
                self.assertEqual(self.verify(f"job-0{attempt}"),
                                 [f"job-0{i}" for i in range(attempt, 0, -1)])

    def test_rejects_invalid_chain(self):
        cases = [
            ("jobs/job-03/cpu-preflight.json", "attempt", 4),
            ("jobs/job-03/cpu-preflight.json", "retry_of", "job-01"),
            ("jobs/job-02/cpu-preflight.json", "attempt", 1),
            ("jobs/job-02/cpu-preflight.json", "datasets", ["other"]),
            ("jobs/job-02/cpu-preflight.json", "source_commit", "changed"),
            ("paired-p1-attempt3-preparation.json", "source_correction_sha256", "wrong"),
            ("paired-p1-attempt3-preparation.json", "old_notebook_sha256", "wrong"),
            ("paired-p1-attempt3-preparation.json", "hard_wall_seconds", 18000),
            ("paired-p1-retry-preparation.json", "notebook_sha256", "wrong"),
            ("outputs/job-01/collected/terminal.json", "remote_status", "RUNNING"),
            ("outputs/job-02/collected/terminal.json", "pre_cancel_status", "RUNNING"),
            ("outputs/job-02/collected/terminal.json", "job", "another-job"),
        ]
        for filename, key, value in cases:
            with self.subTest(filename=filename, key=key):
                path = self.root / filename
                original = path.read_bytes()
                try:
                    data = json.loads(original)
                    data[key] = value
                    self.write(path, data)
                    with self.assertRaises(AssertionError):
                        self.verify()
                finally:
                    path.write_bytes(original)

    def test_rejects_changed_notebook_and_missing_retirement(self):
        notebook = self.jobs / "job-03/kernel/notebook.ipynb"
        original = notebook.read_bytes()
        notebook.write_bytes(original + b" ")
        with self.assertRaises(AssertionError):
            self.verify()
        notebook.write_bytes(original)
        (self.outputs / "job-01/collected/terminal.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify()

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from p11_mac_job import run


class PMacJobTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cwd = Path.cwd()
        os.chdir(self.temp.name)
        self.handoff = Path("handoff")
        self.handoff.mkdir()
        self.disk = patch(
            "p11_mac_job.shutil.disk_usage",
            return_value=SimpleNamespace(free=200 * 2**30),
        )
        self.disk.start()

    def tearDown(self):
        self.disk.stop()
        os.chdir(self.cwd)
        self.temp.cleanup()

    def test_existing_R_lock_is_not_changed(self):
        lock = self.handoff / "mac-model.lockdir"
        lock.mkdir()
        (lock / "owner.json").write_text('{"session":"R"}')
        with self.assertRaises(FileExistsError):
            run(
                "P-test",
                [sys.executable, "-c", "pass"],
                Path("out"),
                handoff=self.handoff,
            )
        self.assertEqual((lock / "owner.json").read_text(), '{"session":"R"}')
        self.assertFalse(Path("out").exists())

    def test_complete_records_child_and_releases_lock(self):
        result = run(
            "P-test",
            [sys.executable, "-c", "print('done')"],
            Path("out"),
            handoff=self.handoff,
        )
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["returncode"], 0)
        self.assertEqual(Path("out/worker.log").read_text().strip(), "done")
        self.assertFalse((self.handoff / "mac-model.lockdir").exists())

    def test_timeout_stops_child_and_records_failure(self):
        with self.assertRaises(TimeoutError):
            run(
                "P-test",
                [sys.executable, "-c", "import time;time.sleep(60)"],
                Path("out"),
                seconds=0.1,
                handoff=self.handoff,
            )
        record = json.loads(Path("out/run.json").read_text())
        self.assertEqual(record["error_type"], "TimeoutError")
        self.assertFalse((self.handoff / "mac-model.lockdir").exists())
        with self.assertRaises(ProcessLookupError):
            os.kill(record["worker_pid"], 0)

    def test_low_disk_does_not_claim(self):
        with (
            patch(
                "p11_mac_job.shutil.disk_usage",
                return_value=SimpleNamespace(free=119 * 2**30),
            ),
            self.assertRaises(RuntimeError),
        ):
            run(
                "P-test",
                [sys.executable, "-c", "pass"],
                Path("out"),
                handoff=self.handoff,
            )
        self.assertFalse((self.handoff / "mac-model.lockdir").exists())

    def test_cleanup_lock_blocks_launch_and_is_preserved(self):
        cleanup = self.handoff / "disk-cleanup.lockdir"
        cleanup.mkdir()
        with self.assertRaisesRegex(RuntimeError, "Cleanup owns"):
            run(
                "P-test",
                [sys.executable, "-c", "pass"],
                Path("out"),
                handoff=self.handoff,
            )
        self.assertTrue(cleanup.is_dir())
        self.assertFalse((self.handoff / "mac-model.lockdir").exists())
        self.assertFalse(Path("out").exists())

    def test_invalid_or_excessive_budget_never_claims(self):
        for seconds in (0, -1, 6901, float("inf"), float("nan")):
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                run(
                    "P-test",
                    [sys.executable, "-c", "pass"],
                    Path("out"),
                    seconds,
                    self.handoff,
                )
        self.assertFalse((self.handoff / "mac-model.lockdir").exists())

    def test_disk_drop_stops_only_own_worker(self):
        with (
            patch(
                "p11_mac_job.shutil.disk_usage",
                side_effect=[
                    SimpleNamespace(free=200 * 2**30),
                    SimpleNamespace(free=59 * 2**30),
                ],
            ),
            self.assertRaisesRegex(RuntimeError, "below60GiB"),
        ):
            run(
                "P-test",
                [sys.executable, "-c", "import time;time.sleep(60)"],
                Path("out"),
                handoff=self.handoff,
            )
        record = json.loads(Path("out/run.json").read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(record["worker_pid"], 0)
        self.assertFalse((self.handoff / "mac-model.lockdir").exists())


if __name__ == "__main__":
    unittest.main()

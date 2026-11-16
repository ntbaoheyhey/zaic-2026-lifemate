import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from r11_mac_job import run


class RMacJobTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cwd = Path.cwd()
        os.chdir(self.temp.name)
        self.handoff = Path("handoff")
        self.handoff.mkdir()
        self.disk = patch(
            "r11_mac_job.shutil.disk_usage",
            return_value=SimpleNamespace(free=200 * 2**30),
        )
        self.disk.start()

    def tearDown(self):
        self.disk.stop()
        os.chdir(self.cwd)
        self.temp.cleanup()

    def test_existing_P_lock_is_not_changed(self):
        lock = self.handoff / "mac-model.lockdir"
        lock.mkdir()
        (lock / "owner.json").write_text('{"session":"P"}')
        with self.assertRaises(FileExistsError):
            run(
                "R-test",
                [sys.executable, "-c", "pass"],
                Path("out"),
                handoff=self.handoff,
            )
        self.assertEqual((lock / "owner.json").read_text(), '{"session":"P"}')
        self.assertFalse(Path("out").exists())

    def test_complete_records_child_and_releases_lock(self):
        result = run(
            "R-test",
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
                "R-test",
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
                "r11_mac_job.shutil.disk_usage",
                return_value=SimpleNamespace(free=119 * 2**30),
            ),
            self.assertRaises(RuntimeError),
        ):
            run(
                "R-test",
                [sys.executable, "-c", "pass"],
                Path("out"),
                handoff=self.handoff,
            )
        self.assertFalse((self.handoff / "mac-model.lockdir").exists())


if __name__ == "__main__":
    unittest.main()

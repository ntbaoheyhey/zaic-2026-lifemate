import json
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v22_jobs import finish_timestamp, seal
from v22_worker import run_deadline


class CalendarDeadlineTests(unittest.TestCase):
    finish_by = "2026-11-15T04:00:00+07:00"

    def test_worker_counts_queue_delay_and_keeps_the_smaller_runtime_cap(self):
        finish = finish_timestamp(self.finish_by)
        for remaining, expected in ((900, 800), (7200, 3500)):
            with (
                self.subTest(remaining=remaining),
                patch("time.time", return_value=finish - remaining),
                patch("time.monotonic", return_value=10000),
            ):
                deadline = run_deadline(
                    {"hard_wall_seconds": 3600, "finish_by": self.finish_by}
                )
                self.assertEqual(deadline, 10000 + expected)

    def test_worker_rejects_expired_or_ambiguous_deadlines_before_setup(self):
        for value in ("2026-11-15T04:00:00", "not-a-date"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run_deadline({"hard_wall_seconds": 3600, "finish_by": value})
        finish = finish_timestamp(self.finish_by)
        for remaining in (-1, 0, 100):
            with (
                self.subTest(remaining=remaining),
                patch("time.time", return_value=finish - remaining),
                self.assertRaisesRegex(ValueError, "expired"),
            ):
                run_deadline({"hard_wall_seconds": 3600, "finish_by": self.finish_by})

    def test_legacy_worker_retains_its_original_runtime_budget(self):
        with patch("time.monotonic", return_value=10000):
            self.assertEqual(run_deadline({"hard_wall_seconds": 3600}), 13500)

    def test_notebook_enforces_the_queued_budget_independently_of_worker(self):
        finish = finish_timestamp(self.finish_by)
        for remaining in (900, 7200, -1):
            with (
                self.subTest(remaining=remaining),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root = Path(tmp)
                work = root / "working"
                work.mkdir()
                plan = {
                    "job": "deadline-fixture",
                    "authorization": "fixture",
                    "training": True,
                    "hard_wall_seconds": 3600,
                    "finish_by": self.finish_by,
                    "pins": {},
                }
                report = seal(plan, b"pass\n", root / "input")
                self.assertEqual(report["finish_by"], self.finish_by)
                notebook = json.loads(
                    (root / "input/kernel/notebook.ipynb").read_text()
                )
                code = "".join(notebook["cells"][0]["source"])
                code = code.replace("/kaggle/input", str(root / "input"))
                code = code.replace("/kaggle/working", str(work))
                script = root / "bootstrap.py"
                script.write_text(code)
                with (
                    patch("time.time", return_value=finish - remaining),
                    patch("time.monotonic", return_value=10000),
                    patch("subprocess.Popen") as process,
                ):
                    process.return_value.wait.return_value = 0
                    if remaining < 0:
                        with self.assertRaisesRegex(RuntimeError, "expired"):
                            runpy.run_path(str(script))
                        process.assert_not_called()
                        self.assertEqual(list(work.iterdir()), [])
                        continue
                    runpy.run_path(str(script))
                    process.return_value.wait.assert_called_once_with(
                        timeout=min(remaining, 3600) - 40
                    )
                result = json.loads((work / "wall-result.json").read_text())
                self.assertEqual(
                    result["effective_budget_seconds"], min(remaining, 3600)
                )
                self.assertEqual(result["hard_budget_seconds"], 3600)


if __name__ == "__main__":
    unittest.main()

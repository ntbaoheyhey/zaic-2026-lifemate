import json
import tempfile
import unittest
from pathlib import Path

from submission_runtime import HardWatchdog
from test_v19_rollout_execution import ScriptedFactory
from v19_rollout_worker import run_once


class RolloutWorkerTests(unittest.TestCase):
    def test_complete_once_and_existing_output_refused(self):
        attempts = [{"id": "source", "attempt": i} for i in range(2)]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "run"
            worker = HardWatchdog(ScriptedFactory, {}, seconds=2, startup=10)
            report = run_once(worker, attempts, output)
            self.assertTrue(report["complete"])
            self.assertEqual(report["completed"], 2)
            self.assertEqual(report["worker_loads"], 1)
            self.assertIsNone(worker.process)
            for attempt in report["attempts"]:
                result = json.loads((output / attempt["outcome"]).read_text())
                self.assertEqual(len(result["prediction"]["tool_calls"]), 1)
            with self.assertRaises(FileExistsError):
                run_once(worker, attempts, output)

    def test_timeout_keeps_actual_calls_without_reload_or_missing_statuses(self):
        attempts = [{"id": "source", "attempt": i} for i in range(2)]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "run"
            worker = HardWatchdog(
                ScriptedFactory, {"mode": "hang"}, seconds=1, startup=10
            )
            report = run_once(worker, attempts, output)
            self.assertFalse(report["complete"])
            self.assertEqual(report["completed"], 1)
            self.assertEqual(len(report["load_seconds"]), 1)
            self.assertEqual(report["attempts"][1]["status"], "not_attempted")
            self.assertEqual(report["stopped_reason"], "worker_lost_no_reload")
            result = json.loads((output / report["attempts"][0]["outcome"]).read_text())
            self.assertEqual(len(result["prediction"]["tool_calls"]), 1)
            self.assertEqual(result["trace"]["stop_reason"], "hard_timeout")

    def test_duplicate_or_extra_dispatch_fields_refused_before_start(self):
        for attempts in (
            [{"id": "source", "attempt": 0}] * 2,
            [{"id": "source", "attempt": 0, "label": {}}],
        ):
            with tempfile.TemporaryDirectory() as tmp:
                worker = HardWatchdog(ScriptedFactory, {})
                with self.assertRaises(ValueError):
                    run_once(worker, attempts, Path(tmp) / "run")
                self.assertIsNone(worker.process)

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_p2_llm_recovery import training_runner_source


class TrainingObserverTests(unittest.TestCase):
    def scope(self, process, elapsed=0):
        clock = Mock()
        clock.monotonic.return_value = elapsed
        scope = {
            "json": json,
            "subprocess": Mock(Popen=Mock(return_value=process)),
            "time": clock,
            "started": 0,
        }
        scope["subprocess"].TimeoutExpired = subprocess.TimeoutExpired
        exec(training_runner_source(60), scope)  # noqa: S102
        return scope

    def test_reports_complete_updates_once_without_raw_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            updates = output / "updates.jsonl"
            updates.write_text('{"step": 1, "transcript": "private"}\n{"step":')
            process = Mock()
            process.poll.side_effect = [None, None, 0]
            process.returncode = 0
            scope = self.scope(process)
            scope["time"].sleep.side_effect = lambda _: updates.write_text(
                '{"step": 1, "transcript": "private"}\n{"step": 2}\n'
            )
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                result = scope["run_training"](
                    ["trainer"],
                    output=output,
                    log_path=output / "train.log",
                    cwd=output,
                    env={"OFFLINE": "1"},
                )
            self.assertIs(result, process)
            self.assertEqual(stdout.getvalue().count("training_progress"), 2)
            self.assertNotIn("private", stdout.getvalue())
            self.assertNotIn("transcript", stdout.getvalue())
            process.terminate.assert_not_called()

    def test_deadline_stops_child_and_preserves_checkpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            checkpoint = output / "saved-boundary"
            checkpoint.write_bytes(b"unchanged")
            process = Mock()
            process.poll.return_value = None
            process.wait.side_effect = [subprocess.TimeoutExpired("trainer", 15), 0]
            scope = self.scope(process, elapsed=61)
            with self.assertRaisesRegex(TimeoutError, "checkpoints retained"):
                scope["run_training"](
                    ["trainer"],
                    output=output,
                    log_path=output / "train.log",
                    cwd=output,
                    env={},
                )
            process.terminate.assert_called_once()
            process.kill.assert_called_once()
            self.assertEqual(checkpoint.read_bytes(), b"unchanged")

    def test_budget_must_be_bounded_positive_integer(self):
        for budget in [0, -1, True, 1.5, 43201]:
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                training_runner_source(budget)

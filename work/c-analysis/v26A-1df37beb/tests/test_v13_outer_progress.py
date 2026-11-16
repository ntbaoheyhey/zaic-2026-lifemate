"""T052 operational visibility preserves real POSIX subprocess outcomes."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_outer_progress as telemetry
import v13_startup_evidence as startup


class Flushed(io.StringIO):
    def __init__(self):
        super().__init__()
        self.flushes = 0

    def flush(self):
        self.flushes += 1


class ProgressTests(unittest.TestCase):
    def observer(self, **kwargs):
        stream = Flushed()
        return telemetry.Progress(stream, interval=0.01, **kwargs), stream

    def compare(self, code, **kwargs):
        command = [sys.executable, "-c", code, "--mode", "strict"]
        observer, stream = self.observer()
        results = []
        for run in (subprocess.run, observer.run):
            try:
                value = run(command, **kwargs)
                result = (
                    "completed",
                    value.args,
                    value.returncode,
                    value.stdout,
                    value.stderr,
                )
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                result = (
                    type(error).__name__,
                    error.cmd,
                    getattr(error, "returncode", None),
                    error.output,
                    error.stderr,
                )
            results.append(result)
        self.assertEqual(results[0], results[1])
        rows = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(stream.flushes, len(rows))
        self.assertEqual([row["index"] for row in rows], list(range(len(rows))))
        self.assertTrue(all(row["elapsed_seconds"] >= 0 for row in rows))
        self.assertFalse(observer.errors)
        return results[0], rows

    def test_slow_binary_argv_environment_and_stdin(self):
        result, rows = self.compare(
            "import sys,os,time;time.sleep(.08);sys.stdout.buffer.write(sys.stdin.buffer.read());"
            "sys.stderr.write(repr(sys.argv[1:])+os.environ['T052_PARITY'])",
            input=b"input\x00\xff\n",
            capture_output=True,
            env={**os.environ, "T052_PARITY": "exact env"},
        )
        self.assertEqual(result[3], b"input\x00\xff\n")
        self.assertTrue(any(row["event"] == "active" for row in rows))
        children = [row for row in rows if row["event"] == "child_launch"]
        self.assertEqual(len(children), 1)
        self.assertGreater(children[0]["pid"], 0)
        self.assertEqual(children[0]["mode"], "strict")

    def test_nonzero_and_checked_exception(self):
        for check in (False, True):
            with self.subTest(check=check):
                self.compare(
                    "import sys;print('out');sys.stderr.write('err');sys.exit(7)",
                    check=check,
                    capture_output=True,
                    text=True,
                )

    def test_early_startup_stderr_witness_remains_exact(self):
        stderr = startup.WARNING + "Profiler warning: observer overhead\nunfinished"
        result, _ = self.compare(
            "import sys;sys.stderr.write(" + repr(stderr) + ");sys.exit(2)",
            capture_output=True,
            text=True,
        )
        witness = startup.validate_child_stderr(
            {"startup_kind": "reviewed_early_failure"}, result[4]
        )
        self.assertEqual(witness["stderr"], stderr)

    def test_simultaneous_large_streams_do_not_deadlock_or_truncate(self):
        result, _ = self.compare(
            "import sys,threading;"
            "t=threading.Thread(target=lambda:sys.stderr.buffer.write(b'e'*2097152));"
            "t.start();sys.stdout.buffer.write(b'o'*2097152);t.join()",
            capture_output=True,
        )
        self.assertEqual(len(result[3]), 2097152)
        self.assertEqual(len(result[4]), 2097152)

    def test_existing_timeout_preserves_partial_output_and_exception(self):
        self.compare(
            "import sys,time;print('ready',flush=True);sys.stderr.write('err');sys.stderr.flush();time.sleep(2)",
            capture_output=True,
            timeout=0.15,
        )

    def test_incomplete_journal_line_waits_and_multiple_streams_stay_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / name for name in ("pair.jsonl", "install.jsonl")]
            observer, stream = self.observer(follow_paths=paths)
            record = {
                "schema": "lifemate.outer-progress.v1",
                "index": 0,
                "event": "active",
                "mode": "default",
                "pid": 42,
            }
            line = json.dumps(record).encode()
            paths[0].write_bytes(line[:12])
            observer.forward(stage="installation", started=time.monotonic())
            self.assertEqual(stream.getvalue(), "")
            paths[0].write_bytes(line + b"\n")
            paths[1].write_bytes(line + b"\n")
            observer.forward(stage="installation", started=time.monotonic())
            observer.forward(stage="installation", started=time.monotonic())
            rows = [json.loads(line) for line in stream.getvalue().splitlines()]
            self.assertEqual(len(rows), 2)
            self.assertEqual(
                {row["observed_stream"] for row in rows}, set(map(str, paths))
            )
            self.assertEqual(paths[0].read_bytes(), line + b"\n")
            self.assertFalse(observer.errors)

    def test_both_modes_and_finalization_failure_keep_exact_exception(self):
        observer, stream = self.observer()
        error = ValueError("finalization failed")
        outputs = []
        for run, context in ((subprocess.run, None), (observer.run, observer)):
            rows = []
            try:
                for mode, status in (("default", 3), ("strict", 0)):
                    result = run(
                        [
                            sys.executable,
                            "-c",
                            f"import sys;print({mode!r});sys.exit({status})",
                        ],
                        capture_output=True,
                    )
                    rows.append((result.returncode, result.stdout, result.stderr))
            finally:
                with self.assertRaises(ValueError) as caught:
                    if context is None:
                        raise error
                    with context.stage("final_collection"):
                        raise error
                self.assertIs(caught.exception, error)
            outputs.append(rows)
        self.assertEqual(outputs[0], outputs[1])
        last = json.loads(stream.getvalue().splitlines()[-1])
        self.assertEqual(last["stage"], "final_collection")
        self.assertFalse(last["completed"])

    def test_failing_sink_and_timer_do_not_replace_result(self):
        class Broken:
            def write(self, line):
                raise OSError("sink unavailable")

        with tempfile.TemporaryDirectory() as directory:
            journal = Path(directory) / "progress.jsonl"
            observer = telemetry.Progress(Broken(), interval=0.01, journal_path=journal)
            with patch.object(
                threading.Thread,
                "start",
                side_effect=RuntimeError("thread unavailable"),
            ):
                result = observer.run(
                    [sys.executable, "-c", "print('exact')"], capture_output=True
                )
            self.assertEqual(result.stdout, b"exact\n")
            self.assertEqual(result.returncode, 0)
            self.assertTrue(observer.errors)
            self.assertIn('"child_exit"', journal.read_text())

    def test_launch_error_and_argument_errors_match(self):
        observer, _ = self.observer()
        for kwargs in (
            {"input": b"x", "stdin": subprocess.PIPE},
            {"capture_output": True, "stdout": subprocess.PIPE},
        ):
            messages = []
            for run in (subprocess.run, observer.run):
                with self.assertRaises(ValueError) as caught:
                    run([sys.executable], **kwargs)
                messages.append(str(caught.exception))
            self.assertEqual(*messages)
        for run in (subprocess.run, observer.run):
            with self.assertRaises(FileNotFoundError):
                run(["/nonexistent/t052-child"])

    def test_redirected_output_and_quiet_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            observer = telemetry.Progress(
                echo=False,
                interval=0.01,
                journal_path=root / "operational/progress.jsonl",
            )
            outputs = []
            for i, run in enumerate((subprocess.run, observer.run)):
                target = root / str(i)
                with target.open("wb") as handle:
                    result = run(
                        [
                            sys.executable,
                            "-c",
                            "import sys;print('o',flush=True);sys.stderr.write('e')",
                        ],
                        stdout=handle,
                        stderr=subprocess.STDOUT,
                    )
                self.assertIsNone(result.stdout)
                self.assertIsNone(result.stderr)
                outputs.append(target.read_bytes())
            self.assertEqual(*outputs)
            self.assertFalse(observer.errors)


if __name__ == "__main__":
    unittest.main()

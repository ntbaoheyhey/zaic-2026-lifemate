import copy
import os
import signal
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from submission_runtime import (
    CudaSubmissionSample,
    HardWatchdog,
    RecordedEnvironment,
    run_guarded_samples,
)

from lifemate.run_io import RunStore


class SyntheticEnv:
    def __init__(self, hang=False):
        self.calls, self.hang = [], hang

    def call(self, name, arguments=None):
        self.calls.append({"name": name, "arguments": copy.deepcopy(arguments or {})})
        if self.hang:
            time.sleep(10)
        return {"ok": True}

    def get_tool_calls(self):
        return copy.deepcopy(self.calls)

    def get_state_hash(self):
        return f"synthetic-state-{len(self.calls)}"

    def validate(self, *args):
        return {"ok": True}


class SyntheticSample:
    def __init__(self, settings):
        self.count = 0
        # Prove the deadline does not depend on graceful termination/cooperation.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)

    def __call__(self, row, publish):
        self.count += 1
        if row.get("mode") == "exit":
            os._exit(7)
        env = RecordedEnvironment(SyntheticEnv(row.get("mode") == "tool"), publish)
        if row.get("mode") != "before":
            env.call("synthetic.write", {"value": "test"})
        if row.get("mode") in {"before", "after"}:
            time.sleep(10)
        if row.get("mode") == "error":
            raise RuntimeError("synthetic private content must not be logged")
        return {
            "prediction": {
                "tool_calls": env.get_tool_calls(),
                "state_hash": env.get_state_hash(),
            },
            "trace": {
                "elapsed_seconds": 0.001,
                "stop_reason": "done",
                "timed_out": False,
                "execution_error": False,
                "worker_samples": self.count,
            },
        }


class StartupFailureSample:
    def __init__(self, settings):
        raise ValueError("synthetic private startup content must not be logged")


class SubmissionWatchdogTests(unittest.TestCase):
    def test_final_cleanup_reaps_slow_killed_worker_without_extending_sample_cleanup(
        self,
    ):
        from paired_retrieval_audio import SharedFactory

        for final, teardown in ((False, 2), (True, 2), (True, 31)):
            with self.subTest(final=final, teardown=teardown):
                worker = HardWatchdog(SyntheticSample, {})
                process, connection = Mock(), Mock()
                worker.process, worker.connection = process, connection
                waited = []
                process.join.side_effect = lambda timeout, waited=waited: waited.append(
                    timeout
                )
                process.is_alive.side_effect = lambda waited=waited, teardown=teardown: (
                    not waited or waited[-1] < teardown
                )
                shared = SharedFactory(["main-bm25"])
                shared.worker = worker
                close = shared.close if final else worker.close
                if final and teardown == 2:
                    close()
                    process.close.assert_called_once()
                    connection.close.assert_called_once()
                    self.assertIsNone(worker.process)
                    self.assertIsNone(worker.connection)
                else:
                    with self.assertRaisesRegex(RuntimeError, "did not exit"):
                        close()
                    process.close.assert_not_called()
                process.kill.assert_called_once()
                self.assertEqual(waited, [30 if final else 1])
                self.assertEqual(worker.seconds, 30)

    def test_startup_failure_reports_type_and_location_without_private_message(self):
        watchdog = HardWatchdog(StartupFailureSample, {}, startup=10)
        with self.assertRaisesRegex(RuntimeError, "did not initialize") as caught:
            watchdog.start()
        message = str(caught.exception)
        self.assertIn("ValueError", message)
        self.assertIn("test_submission_runtime.py", message)
        self.assertNotIn("private startup content", message)
        self.assertIsNone(watchdog.process)
        self.assertIsNone(watchdog.connection)

    def test_smoke_failure_stops_before_sixth_sample_and_resume_preserves_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = [
                {"id": f"synthetic-{i}", "mode": "error" if i == 2 else "ok"}
                for i in range(6)
            ]
            ids = [row["id"] for row in rows]
            metadata = {"config": {"split": "train"}}
            watchdog = HardWatchdog(SyntheticSample, {}, seconds=2)
            with RunStore(root / "out.jsonl", metadata, ids) as store:
                with self.assertRaisesRegex(ValueError, "smoke prefix"):
                    run_guarded_samples(
                        rows, store, watchdog, root / "attempts", check_first=5
                    )
                self.assertEqual(store.completed, ids[:5])
                self.assertFalse((root / "attempts/000005").exists())
            with (
                RunStore(root / "out.jsonl", metadata, ids, resume=True) as store,
                patch.object(watchdog, "run", side_effect=AssertionError("retry")),
                self.assertRaisesRegex(ValueError, "smoke prefix"),
            ):
                run_guarded_samples(
                    rows, store, watchdog, root / "attempts", check_first=5
                )

    def test_supplied_session_rejected_calls_and_read_only_log_copies(self):
        from lifemate.data import load_runtime

        root = os.getenv("LIFEMATE_DATA_ROOT")
        if not root:
            self.skipTest("Requires supplied runtime, no sample data is accessed")
        runtime = load_runtime(Path(root), "train")
        # Synthetic initial state; never opens a training/dev environment file.
        original = runtime.Session(
            "synthetic-journal",
            {"_meta": {"tools": [], "current_time": "2026-01-01T00:00:00"}},
            {"apps": []},
        )
        events = []
        env = RecordedEnvironment(
            original, lambda value: events.append(copy.deepcopy(value))
        )
        result = env.call("synthetic.unknown", {"number": 1})
        self.assertFalse(result["ok"])
        calls = env.get_tool_calls()
        count = len(events)
        env.get_tool_calls()
        self.assertEqual(len(events), count)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls, events[-1]["tool_calls"])
        self.assertEqual(calls, events[-2]["tool_calls"])
        self.assertEqual(env.get_state_hash(), events[-1]["state_hash"])

    def test_fixed_hard_limit_cannot_be_disabled_or_extended(self):
        self.assertEqual(HardWatchdog(SyntheticSample, {}).seconds, 30)
        for value in (0, -1, 30.001, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                HardWatchdog(SyntheticSample, {}, seconds=value)

    def test_noncooperative_timeouts_kill_worker_preserve_calls_and_no_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            for mode, calls in (("before", 0), ("after", 1), ("tool", 1)):
                with self.subTest(mode=mode):
                    watchdog = HardWatchdog(SyntheticSample, {}, seconds=0.2)
                    try:
                        watchdog.start()
                        pid = watchdog.process.pid
                        result = watchdog.run(
                            {"id": mode, "mode": mode}, Path(tmp) / mode
                        )
                        self.assertTrue(result["trace"]["watchdog_fired"])
                        self.assertTrue(result["trace"]["timed_out"])
                        self.assertLess(result["trace"]["elapsed_seconds"], 1.5)
                        self.assertEqual(len(result["prediction"]["tool_calls"]), calls)
                        self.assertIsNone(watchdog.process)
                        with self.assertRaises(ProcessLookupError):
                            os.kill(pid, 0)
                        if mode == "tool":
                            self.assertIsNone(result["prediction"]["state_hash"])
                            self.assertEqual(
                                result["trace"]["pending_tool_call"]["name"],
                                "synthetic.write",
                            )
                            self.assertTrue(result["trace"]["actual_calls_complete"])
                            self.assertFalse(result["trace"]["tool_completion_known"])
                        else:
                            self.assertEqual(
                                result["prediction"]["state_hash"],
                                f"synthetic-state-{calls}",
                            )
                        with self.assertRaises(FileExistsError):
                            watchdog.run({"id": mode}, Path(tmp) / mode)
                        # Next ID starts a fresh model process, never repeats the timed-out ID.
                        good = watchdog.run(
                            {"id": "next"}, Path(tmp) / (mode + "-next")
                        )
                        self.assertFalse(good["trace"]["timed_out"])
                        self.assertEqual(good["trace"]["worker_samples"], 1)
                    finally:
                        watchdog.close()

    def test_success_reuses_worker_and_errors_preserve_completed_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            watchdog = HardWatchdog(SyntheticSample, {}, seconds=2)
            try:
                for i in range(2):
                    result = watchdog.run({"id": str(i)}, Path(tmp) / str(i))
                    self.assertEqual(result["trace"]["worker_samples"], i + 1)
                    self.assertEqual(len(result["prediction"]["tool_calls"]), 1)
                self.assertEqual(len(watchdog.load_seconds), 1)
                failed = watchdog.run({"id": "e", "mode": "error"}, Path(tmp) / "e")
                self.assertEqual(failed["trace"]["stop_reason"], "worker_error")
                self.assertEqual(len(failed["prediction"]["tool_calls"]), 1)
                crashed = watchdog.run({"id": "c", "mode": "exit"}, Path(tmp) / "c")
                self.assertEqual(crashed["trace"]["stop_reason"], "worker_exit")
            finally:
                watchdog.close()

    def test_durable_outcome_resume_never_replays_and_unresolved_attempt_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            watchdog = HardWatchdog(SyntheticSample, {}, seconds=2)
            try:
                watchdog.run({"id": "one"}, root / "attempts/000000")
            finally:
                watchdog.close()
            metadata = {"config": {"split": "train"}}
            with RunStore(root / "out.jsonl", metadata, ["one", "two"]) as store:
                with patch.object(watchdog, "run", side_effect=AssertionError("retry")):
                    run_guarded_samples(
                        [{"id": "one"}], store, watchdog, root / "attempts"
                    )
                self.assertEqual(store.completed, ["one"])
                (root / "attempts/000001").mkdir()
                with self.assertRaisesRegex(ValueError, "Unresolved"):
                    run_guarded_samples(
                        [{"id": "one"}, {"id": "two"}],
                        store,
                        watchdog,
                        root / "attempts",
                    )
            self.assertEqual(len((root / "out.jsonl").read_text().splitlines()), 1)

    def test_submission_entrypoint_creates_one_env_and_preserves_original_calls(self):
        sample = CudaSubmissionSample.__new__(CudaSubmissionSample)
        sample.root, sample.catalog, sample.backend = Path("."), {}, object()
        sample.config, sample.tensor_count = (
            {
                "controller": "native",
                "context_limit": 100,
                "block_repeated_calls": True,
                "soft_stop_seconds": 8.0,
            },
            1,
        )
        from types import SimpleNamespace
        from unittest.mock import Mock

        sample.runtime = SimpleNamespace(ToolEnv=Mock(return_value=SyntheticEnv()))
        events = []

        def pipeline(row, split, root, catalog, env, backend, **kwargs):
            self.assertEqual(
                kwargs,
                {
                    "controller": "native",
                    "block_repeated_calls": True,
                    "soft_stop_seconds": 8.0,
                },
            )
            env.call("synthetic.write", {"value": 2})
            return (
                {
                    "tool_calls": env.get_tool_calls(),
                    "state_hash": env.get_state_hash(),
                },
                {},
                None,
            )

        with patch("lifemate.pipeline.run_sample", side_effect=pipeline):
            result = sample(
                {"id": "synthetic"}, lambda e: events.append(copy.deepcopy(e))
            )
        sample.runtime.ToolEnv.assert_called_once_with(
            "train", "synthetic", root=Path(".")
        )
        self.assertEqual(result["prediction"]["tool_calls"], events[-1]["tool_calls"])
        self.assertIsNotNone(events[1]["pending_tool_call"])
        self.assertEqual(len(events[-1]["tool_calls"]), 1)


if __name__ == "__main__":
    unittest.main()

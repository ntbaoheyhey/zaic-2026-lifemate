import hashlib
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from v22_release_runtime import ReleaseStore, ReleaseWatchdog

from lifemate.run_io import atomic_json


class TestEnvironment:
    def __init__(self, sample_id):
        self.id, self.calls, self.state = sample_id, [], 0

    def call(self, name, arguments):
        self.calls.append({"tool": name, "arguments": arguments})
        self.state += 1
        if name == "slow":
            time.sleep(5)
        return {"value": self.state}

    def validate(self, *args):
        return True

    def get_state_hash(self):
        return hashlib.sha256(str(self.state).encode()).hexdigest()

    def get_tool_calls(self):
        return self.calls.copy()


class TestHandler:
    def __init__(self, settings):
        self.settings = settings

    def __call__(self, row, publish):
        env = self.sample_environment(row["id"], publish)
        if self.settings.get("exit"):
            os._exit(7)
        env.call("slow" if self.settings.get("slow_tool") else "add", {"n": 1})
        if self.settings.get("stall"):
            time.sleep(5)
        return {
            "prediction": {"tool_calls": ["untrusted"], "state_hash": "fake"},
            "trace": {"stop_reason": "complete", "timed_out": False},
        }


class ReleaseRuntimeTests(unittest.TestCase):
    def outcome(self, settings, seconds=1):
        with tempfile.TemporaryDirectory() as d:
            worker = ReleaseWatchdog(
                TestHandler, settings, TestEnvironment, seconds=seconds, startup=10
            )
            try:
                result = worker.run({"id": "sample"}, Path(d) / "sample")
                with self.assertRaises(FileExistsError):
                    worker.run({"id": "sample"}, Path(d) / "sample")
                return result
            finally:
                worker.close(final=True)

    def test_model_cannot_replace_actual_calls_or_environment_hash(self):
        result = self.outcome({})
        self.assertEqual(
            result["prediction"]["tool_calls"], [{"tool": "add", "arguments": {"n": 1}}]
        )
        self.assertEqual(
            result["prediction"]["state_hash"], hashlib.sha256(b"1").hexdigest()
        )
        self.assertFalse(result["trace"]["watchdog_fired"])

    def test_killed_generation_keeps_the_only_environment(self):
        result = self.outcome({"stall": True}, seconds=0.25)
        self.assertTrue(result["trace"]["watchdog_fired"])
        self.assertEqual(len(result["prediction"]["tool_calls"]), 1)
        self.assertEqual(
            result["prediction"]["state_hash"], hashlib.sha256(b"1").hexdigest()
        )
        self.assertLess(result["trace"]["elapsed_seconds"], 1.5)

    def test_blocked_tool_is_interrupted_and_actual_partial_state_retained(self):
        result = self.outcome({"slow_tool": True}, seconds=0.25)
        self.assertTrue(result["trace"]["watchdog_fired"])
        self.assertEqual(result["prediction"]["tool_calls"][0]["tool"], "slow")
        self.assertEqual(
            result["prediction"]["state_hash"], hashlib.sha256(b"1").hexdigest()
        )

    def test_process_exit_preserves_real_initial_state(self):
        result = self.outcome({"exit": True})
        self.assertEqual(result["trace"]["stop_reason"], "worker_exit")
        self.assertEqual(result["prediction"]["tool_calls"], [])
        self.assertEqual(
            result["prediction"]["state_hash"], hashlib.sha256(b"0").hexdigest()
        )

    def test_production_deadline_cannot_be_extended(self):
        with self.assertRaises(ValueError):
            ReleaseWatchdog(TestHandler, {}, TestEnvironment, seconds=31)

    def test_recovery_rebuilds_torn_lines_from_outcomes_without_reexecution(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "submission.jsonl"
            rows = [{"id": "one"}, {"id": "two"}]
            meta = {"release": "pin", "ids": [r["id"] for r in rows]}
            item = {
                "prediction": {"id": "one", "tool_calls": [], "state_hash": "hash"},
                "trace": {"id": "one"},
            }
            with ReleaseStore(output, meta, rows) as store:
                directory = store.attempts / "000000"
                directory.mkdir()
                atomic_json(directory / "input.json", rows[0])
                atomic_json(directory / "outcome.json", item)
                store.append(item)
            output.write_bytes(output.read_bytes() + b'{"id":"two')
            with ReleaseStore(output, meta, rows) as store:
                self.assertEqual(store.completed, ["one"])
                self.assertEqual(
                    [json.loads(r) for r in output.read_text().splitlines()],
                    [item["prediction"]],
                )
            with (
                self.assertRaisesRegex(ValueError, "changed"),
                ReleaseStore(output, {**meta, "release": "other"}, rows),
            ):
                pass
            directory = output.with_suffix(".watchdog") / "000001"
            directory.mkdir()
            atomic_json(directory / "input.json", rows[1])
            with (
                self.assertRaisesRegex(ValueError, "never replay"),
                ReleaseStore(output, meta, rows),
            ):
                pass
            self.assertEqual(json.loads(output.read_text()), item["prediction"])

    def test_append_failure_repairs_both_streams_from_the_durable_outcome(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "submission.jsonl"
            rows = [{"id": "one"}]
            item = {"prediction": {"id": "one", "tool_calls": [], "state_hash": "hash"},
                    "trace": {"id": "one", "elapsed_seconds": 1.2345}}
            with ReleaseStore(output, {}, rows, include_time=True) as store:
                directory = store.attempts / "000000"
                directory.mkdir()
                atomic_json(directory / "input.json", rows[0])
                atomic_json(directory / "outcome.json", item)
                with (
                    patch("v22_release_runtime.os.fsync", side_effect=OSError("interrupted")),
                    self.assertRaises(OSError),
                ):
                    store.append(item)
            output.with_suffix(".traces.jsonl").write_bytes(b'{"id":')
            with ReleaseStore(output, {}, rows, include_time=True) as store:
                self.assertEqual(store.completed, ["one"])
            self.assertEqual(json.loads(output.read_text()), {**item["prediction"], "time": 1234})
            self.assertEqual(json.loads(output.with_suffix(".traces.jsonl").read_text()), item["trace"])

    def test_append_serialization_scales_with_new_rows_not_completed_prefix(self):
        measurements = []
        dumps = json.dumps
        for size in (20, 200):
            with tempfile.TemporaryDirectory() as d:
                rows = [{"id": f"fixture-{index:04d}"} for index in range(size)]
                serialized = []

                def counted(record, _serialized=serialized, **kwargs):
                    value = dumps(record, **kwargs)
                    _serialized.append(len(value.encode()))
                    return value

                with (
                    ReleaseStore(Path(d) / "submission.jsonl", {}, rows, include_time=True) as store,
                    patch("v22_release_runtime.json.dumps", side_effect=counted),
                ):
                    for row in rows:
                        store.append({"prediction": {**row, "tool_calls": [], "state_hash": "hash"},
                                      "trace": {**row, "elapsed_seconds": 1.0}})
                measurements.append(sum(serialized))
        self.assertLessEqual(measurements[1], 11 * measurements[0])


if __name__ == "__main__":
    unittest.main()

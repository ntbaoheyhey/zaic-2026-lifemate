import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from v21_probe_recovery import ReapingProbeWatchdog, pending_ids, unresolved_outcome


class ProbeRecoveryTests(unittest.TestCase):
    def test_gpu_probe_import_does_not_require_the_local_scoring_package(self):
        source = Path(__file__).resolve().parents[1] / "scripts/v21_probe_recovery.py"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / source.name).write_bytes(source.read_bytes())
            (root / "submission_runtime.py").write_text("class HardWatchdog: pass\n")
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    (
                        "import sys;sys.path.insert(0,sys.argv[1]);"
                        "import v21_probe_recovery;"
                        "assert 'v20_score_g0' not in sys.modules;"
                        "assert callable(v21_probe_recovery.pending_ids)"
                    ),
                    str(root),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_unstarted_panel_requires_an_empty_attempt_inventory(self):
        ids = [str(i) for i in range(20)]
        contract = {
            "completed_ids": [],
            "interrupted_ids": [],
            "training": False,
            "all_panels_unstarted": True,
            "attempts_sha256": {},
        }
        self.assertEqual(pending_ids(contract, ids), ids)
        for changed in (
            {"completed_ids": ids[:1]},
            {"interrupted_ids": ids[:1]},
            {"attempts_sha256": {"already-started": "hash"}},
            {"all_panels_unstarted": False},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                pending_ids({**contract, **changed}, ids)

    def test_worker_bootstrap_allows_only_explicit_zero_training_recovery(self):
        from v20_g0_worker import validate_budget

        plan = {
            "phase": "G1",
            "authorization": "USER-APPROVED v21",
            "training": False,
            "training_seconds": 0,
            "hard_wall_seconds": 3600,
            "probe_recovery": {"training": False, "parent_job": "retained"},
        }
        self.assertEqual(validate_budget(plan), "G1")
        for key, value in (
            ("authorization", "USER-APPROVED v20.10"),
            ("training", True),
            ("training_seconds", 1),
            ("hard_wall_seconds", 3601),
            ("hard_wall_seconds", 0),
            ("phase", "G3"),
            ("probe_recovery", {}),
            ("probe_recovery", None),
            ("continuation", {}),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate_budget({**plan, key: value})
        del plan["probe_recovery"]
        with self.assertRaisesRegex(ValueError, "budget"):
            validate_budget(plan)
        plan.update(training=True, training_seconds=1200)
        self.assertEqual(validate_budget(plan), "G1")

    def test_unknown_failed_duration_is_excluded_without_inventing_latency(self):
        from v20_score_g0 import rollout_metric

        ids = ["known", "interrupted"]
        panel = {
            "complete": True,
            "expected": 2,
            "predictions": {sid: {"id": sid, "tool_calls": []} for sid in ids},
            "traces": {
                "known": {
                    "elapsed_seconds": 4.0,
                    "timed_out": False,
                    "execution_error": False,
                    "trace": [],
                },
                "interrupted": {
                    "elapsed_seconds": None,
                    "elapsed_seconds_known": False,
                    "timed_out": False,
                    "execution_error": True,
                    "stop_reason": "recovered_unresolved_attempt",
                },
            },
        }
        measured = {
            "score_with_recorded_timeouts": 50,
            "timeouts": 0,
            "execution_errors": 1,
            "details": [],
        }
        with patch("v20_score_g0.evaluate_train", return_value=measured):
            result = rollout_metric(
                panel, ids, None, {sid: {} for sid in ids}, None, None
            )
            self.assertEqual(result["score"], 50)
            self.assertEqual(result["mean_seconds"], 4)
            self.assertFalse(result["timing_complete"])
            self.assertEqual(result["timing_samples"], 1)
            panel["traces"]["interrupted"]["stop_reason"] = "unexplained"
            with self.assertRaises(ValueError):
                rollout_metric(panel, ids, None, {sid: {} for sid in ids}, None, None)

    def test_only_unstarted_ids_can_run_in_the_original_order(self):
        ids = [str(i) for i in range(20)]
        contract = {
            "completed_ids": ids[:3],
            "interrupted_ids": ids[3:4],
            "training": False,
        }
        self.assertEqual(pending_ids(contract, ids), ids[4:])
        for key, value in [
            ("completed_ids", ids[:4]),
            ("interrupted_ids", ids[4:5]),
            ("training", True),
            ("interrupted_ids", []),
        ]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                pending_ids({**contract, key: value}, ids)

    def test_interrupted_calls_are_preserved_but_never_scored_as_success(self):
        progress = {
            "calls_journaled": True,
            "pending_tool_call": None,
            "state_hash": "actual-recorded-state",
            "tool_calls": [{"name": "test.read", "arguments": {}}],
        }
        prediction, trace = unresolved_outcome("fourth", progress)
        self.assertEqual(prediction["tool_calls"], progress["tool_calls"])
        self.assertEqual(prediction["state_hash"], progress["state_hash"])
        self.assertTrue(trace["execution_error"])
        self.assertFalse(trace["timed_out"])
        self.assertIsNone(trace["elapsed_seconds"])
        self.assertFalse(trace["elapsed_seconds_known"])
        for key, value in [
            ("pending_tool_call", {"name": "test.write"}),
            ("state_hash", None),
            ("calls_journaled", False),
        ]:
            changed = copy.deepcopy(progress)
            changed[key] = value
            with self.assertRaises(ValueError):
                unresolved_outcome("fourth", changed)

    def test_slow_reaping_sends_kill_before_wait_and_cannot_change_sample_deadline(
        self,
    ):
        worker = ReapingProbeWatchdog(Mock(), {})
        process, connection = Mock(), Mock()
        worker.process, worker.connection = process, connection
        process.is_alive.side_effect = [True, False]
        worker.close()
        process.kill.assert_called_once()
        process.join.assert_called_once_with(timeout=30)
        self.assertLess(
            process.method_calls.index(unittest.mock.call.kill()),
            process.method_calls.index(unittest.mock.call.join(timeout=30)),
        )
        self.assertEqual(worker.seconds, 30)
        self.assertIsNone(worker.process)
        self.assertIsNone(worker.connection)

    def test_unreaped_process_blocks_next_sample(self):
        worker = ReapingProbeWatchdog(Mock(), {})
        process = Mock()
        worker.process = process
        process.is_alive.return_value = True
        with self.assertRaisesRegex(RuntimeError, "did not exit"):
            worker.close()
        process.close.assert_not_called()
        self.assertIs(worker.process, process)


if __name__ == "__main__":
    unittest.main()

import unittest
from pathlib import Path

from submission_entrypoint import runtime_config
from submission_runtime import HardWatchdog
from v22_baseline_worker import commands
from v22_measurement import at_budget


class V22MeasurementTests(unittest.TestCase):
    def test_default_submission_budget_stays_thirty(self):
        with self.assertRaises(ValueError):
            HardWatchdog(None, {}, seconds=50)
        with self.assertRaises(ValueError):
            runtime_config({"timeout": 50})
        self.assertEqual(
            HardWatchdog(None, {}, seconds=50, measurement_budget=True).seconds, 50
        )
        self.assertEqual(
            runtime_config({"timeout": 50}, measurement_budget=True)["timeout"], 50
        )
        with self.assertRaises(ValueError):
            HardWatchdog(None, {}, seconds=51, measurement_budget=True)

    def test_thirty_seconds_zeros_slow_samples_without_changing_predictions(self):
        panel = {
            "complete": True,
            "execution_errors": 0,
            "details": [
                {
                    "elapsed_seconds": 30,
                    "score_with_recorded_timeouts": 1,
                    "timed_out": False,
                },
                {
                    "elapsed_seconds": 31,
                    "score_with_recorded_timeouts": 0.5,
                    "timed_out": False,
                },
                {
                    "elapsed_seconds": 50,
                    "score_with_recorded_timeouts": 0,
                    "timed_out": True,
                },
            ],
        }
        self.assertEqual(at_budget(panel, 50)["value"], 50)
        self.assertAlmostEqual(at_budget(panel, 30)["value"], 100 / 3)
        self.assertEqual(at_budget(panel, 50)["timeouts"], 1)
        self.assertEqual(at_budget(panel, 30)["timeouts"], 2)
        self.assertEqual(panel["details"][1]["score_with_recorded_timeouts"], 0.5)

    def test_two_panels_use_distinct_devices_and_explicit_fifty_seconds(self):
        jobs = commands(
            *[Path(x) for x in ("stage", "training", "base", "asr", "output")]
        )
        self.assertEqual(
            [(gpu, panel) for gpu, panel, _ in jobs], [("0", "A152"), ("1", "H150")]
        )
        for _, _, command in jobs:
            self.assertEqual(command[command.index("--watchdog-seconds") + 1], "50")

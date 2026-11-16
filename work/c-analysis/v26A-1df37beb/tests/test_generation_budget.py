import unittest
from unittest.mock import patch

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import run_agent


class GenerationBudgetTests(unittest.TestCase):
    def test_late_generation_is_not_started_and_actual_calls_are_preserved(self):
        clock = [0.0]

        class TimedBackend(NativeBackend):
            def complete(self, *args, **kwargs):
                result = super().complete(*args, **kwargs)
                clock[0] = 8.0
                return result

        backend = TimedBackend([xml("light.list"), "must not be called"])
        env = FakeEnv()
        with patch(
            "lifemate.native_agent.time.monotonic", side_effect=lambda: clock[0]
        ):
            prediction, trace = run_agent(
                item(), CATALOG, env, backend, timeout=10, min_generation_seconds=3
            )
        self.assertEqual(len(backend.messages), 1)
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(trace["stop_reason"], "generation_budget_stop")
        self.assertFalse(trace["timed_out"])
        self.assertEqual(trace["elapsed_seconds"], 8)

    def test_actual_overrun_is_still_a_timeout(self):
        clock = [0.0]

        class SlowEnv(FakeEnv):
            def call(self, *args, **kwargs):
                result = super().call(*args, **kwargs)
                clock[0] = 11.0
                return result

        env = SlowEnv()
        backend = NativeBackend([xml("light.list"), "unused"])
        with patch(
            "lifemate.native_agent.time.monotonic", side_effect=lambda: clock[0]
        ):
            prediction, trace = run_agent(
                item(), CATALOG, env, backend, timeout=10, min_generation_seconds=3
            )
        self.assertTrue(trace["timed_out"])
        self.assertEqual(trace["elapsed_seconds"], 11)
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertEqual(len(prediction["tool_calls"]), 1)

    def test_disabled_budget_keeps_normal_generation_and_invalid_thresholds_fail(self):
        backend = NativeBackend([xml("light.list"), "Done"])
        _, trace = run_agent(item(), CATALOG, FakeEnv(), backend)
        self.assertEqual(len(backend.messages), 2)
        self.assertEqual(trace["stop_reason"], "final_text")
        for value in (-1, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run_agent(
                    item(),
                    CATALOG,
                    FakeEnv(),
                    NativeBackend([]),
                    min_generation_seconds=value,
                )


if __name__ == "__main__":
    unittest.main()

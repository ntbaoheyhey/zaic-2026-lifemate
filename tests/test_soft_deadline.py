import unittest
from unittest.mock import patch

import test_audio_pipeline
from prepare_submission_package import best_config
from submission_entrypoint import runtime_config
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import run_agent
from lifemate.pipeline import run_sample


class SoftDeadlineTests(unittest.TestCase):
    def test_expiry_during_generation_keeps_completed_calls(self):
        clock = [0.0]
        budgets = []

        class Backend(NativeBackend):
            prefix_cache = object()
            last_prefill_seconds = 18.0
            last_cached_tokens = 0

            def complete(self, *args, **kwargs):
                budgets.append((kwargs["max_tokens"], kwargs["deadline"]))
                if len(budgets) == 2:
                    clock[0] = 24.0
                    raise TimeoutError("generation deadline")
                clock[0] = 20.0
                return super().complete(*args, **kwargs)

        env = FakeEnv()
        with patch("time.monotonic", side_effect=lambda: clock[0]):
            prediction, trace = run_agent(
                item(), CATALOG, env, Backend([xml("light.list")]), soft_deadline=24
            )
        self.assertEqual(budgets, [(256, 24), (256, 24)])
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(prediction["state_hash"], env.get_state_hash())
        self.assertEqual(trace["stop_reason"], "soft_deadline")
        self.assertFalse(trace["timed_out"])

    def test_asr_exhausts_budget_before_first_agent_step(self):
        clock = [100.0]
        backend = NativeBackend([])

        def transcribe(*args, deadline):
            self.assertEqual(deadline, 124)
            clock[0] = deadline
            raise TimeoutError("ASR deadline")

        with (
            patch("time.monotonic", side_effect=lambda: clock[0]),
            patch("lifemate.pipeline.transcribe_row", side_effect=transcribe),
        ):
            pred, trace, _ = run_sample(
                test_audio_pipeline.AudioTests().row(),
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                backend,
                asr=object(),
                controller="native",
                soft_deadline_seconds=24,
            )
        self.assertEqual(backend.messages, [])
        self.assertEqual(pred["tool_calls"], [])
        self.assertEqual(trace["stop_reason"], "soft_deadline")
        self.assertFalse(trace["timed_out"])
        self.assertEqual(trace["elapsed_seconds"], 24)

    def test_no_expiry_and_disabled_flag_preserve_control_exactly(self):
        results = []
        for options in ({}, {"soft_deadline": None}, {"soft_deadline": 24}):
            backend = NativeBackend([xml("light.list"), "Done"])
            with patch("time.monotonic", return_value=0):
                pred, trace = run_agent(item(), CATALOG, FakeEnv(), backend, **options)
            results.append((pred, trace, backend.messages, backend.tools))
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0], results[2])

    def test_no_next_call_in_a_batch_after_deadline(self):
        clock = [0.0]

        class Env(FakeEnv):
            def call(self, *args, **kwargs):
                result = super().call(*args, **kwargs)
                clock[0] = 24
                return result

        backend = NativeBackend(
            [xml("light.list") + xml("light.set", id="l1", power="on")]
        )
        env = Env()
        with patch("time.monotonic", side_effect=lambda: clock[0]):
            prediction, trace = run_agent(
                item(), CATALOG, env, backend, soft_deadline=24
            )
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(trace["stop_reason"], "soft_deadline")
        self.assertFalse(trace["timed_out"])

    def test_hard_overrun_stays_timeout_and_expired_start_never_generates(self):
        class Backend(NativeBackend):
            def complete(self, *args, **kwargs):
                clock[0] = 31
                raise TimeoutError("hard overrun")

        clock = [0.0]
        with patch("time.monotonic", side_effect=lambda: clock[0]):
            _, trace = run_agent(
                item(), CATALOG, FakeEnv(), Backend([]), soft_deadline=24
            )
        self.assertTrue(trace["timed_out"])
        backend = NativeBackend([])
        with patch("time.monotonic", return_value=25):
            _, trace = run_agent(item(), CATALOG, FakeEnv(), backend, soft_deadline=24)
        self.assertEqual(backend.messages, [])
        self.assertEqual(trace["stop_reason"], "soft_deadline")

    def test_portable_config_validates_deadline_without_changing_old_packages(self):
        self.assertNotIn("soft_deadline_seconds", runtime_config({}))
        config, _ = best_config(
            {"controller": "native", "flags": ["--soft-deadline-seconds", "24"]}
        )
        self.assertEqual(config["soft_deadline_seconds"], 24)
        for value in (-1, 30, 31, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                runtime_config({"soft_deadline_seconds": value})
        with self.assertRaises(ValueError):
            runtime_config({"controller": "baseline", "soft_deadline_seconds": 24})

    def test_short_next_action_is_admitted_after_a_long_previous_reply(self):
        clock, deadlines = [0.0], []
        durations = iter([14, 2, 1])

        class Backend(NativeBackend):
            prefix_cache = object()
            last_cached_tokens = 256
            last_prefill_seconds = 10.0

            def complete(self, *args, **kwargs):
                clock[0] += next(durations)
                deadlines.append(kwargs["deadline"])
                return super().complete(*args, **kwargs)

        backend = Backend([xml("light.list"), xml("light.set", id="l1", power="on"), "Done"])
        env = FakeEnv()
        with patch("time.monotonic", side_effect=lambda: clock[0]):
            pred, trace = run_agent(
                item(), CATALOG, env, backend, soft_deadline=27, min_generation_seconds=3
            )
        self.assertEqual(len(backend.messages), 3)
        self.assertEqual(len(pred["tool_calls"]), 2)
        self.assertEqual(pred["state_hash"], env.get_state_hash())
        self.assertEqual(trace["stop_reason"], "final_text")
        self.assertEqual(clock[0], 17)
        self.assertEqual(deadlines, [27, 27, 27])
        self.assertFalse(trace["timed_out"])

    def test_overlong_next_reply_stops_at_deadline_and_keeps_completed_calls(self):
        clock, deadlines = [0.0], []

        class Backend(NativeBackend):
            def complete(self, *args, **kwargs):
                deadlines.append(kwargs["deadline"])
                if len(deadlines) == 2:
                    clock[0] = kwargs["deadline"]
                    raise TimeoutError("generation deadline")
                clock[0] = 14
                return super().complete(*args, **kwargs)

        backend, env = Backend([xml("light.list")]), FakeEnv()
        with patch("time.monotonic", side_effect=lambda: clock[0]):
            pred, trace = run_agent(
                item(), CATALOG, env, backend, soft_deadline=27, min_generation_seconds=3
            )
        self.assertEqual(deadlines, [27, 27])
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertEqual(pred["state_hash"], env.get_state_hash())
        self.assertEqual(trace["stop_reason"], "soft_deadline")
        self.assertEqual(clock[0], 27)
        self.assertFalse(trace["timed_out"])

    def test_fast_cached_step_keeps_full_tokens_even_near_soft_boundary(self):
        clock, budgets = [0.0], []

        class Backend(NativeBackend):
            prefix_cache = object()
            last_prefill_seconds = 25.0
            last_cached_tokens = 0

            def complete(self, *args, **kwargs):
                budgets.append(kwargs["max_tokens"])
                clock[0] = 26.0 if len(budgets) == 1 else 27.0
                return super().complete(*args, **kwargs)

        backend = Backend([xml("light.list"), "Done"])
        with patch("time.monotonic", side_effect=lambda: clock[0]):
            _, trace = run_agent(
                item(),
                CATALOG,
                FakeEnv(),
                backend,
                soft_deadline=27.5,
                min_generation_seconds=3,
            )
        self.assertEqual(budgets, [256, 256])
        self.assertEqual(trace["stop_reason"], "final_text")
        self.assertFalse(trace["timed_out"])

    def test_completed_response_gets_reserve_but_no_new_generation(self):
        clock = [0.0]

        class Backend(NativeBackend):
            def complete(self, *args, **kwargs):
                clock[0] = 27.6
                return super().complete(*args, **kwargs)

        backend = Backend([xml("light.list"), "must not generate"])
        env = FakeEnv()
        with patch("time.monotonic", side_effect=lambda: clock[0]):
            pred, trace = run_agent(item(), CATALOG, env, backend, soft_deadline=27.5)
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertEqual(pred["state_hash"], env.get_state_hash())
        self.assertEqual(len(backend.messages), 1)
        self.assertEqual(trace["stop_reason"], "soft_deadline")
        self.assertFalse(trace["timed_out"])

    def test_completion_reserve_leaves_time_to_write_results(self):
        clock = [0.0]

        class Backend(NativeBackend):
            def complete(self, *args, **kwargs):
                clock[0] = 29.5
                return super().complete(*args, **kwargs)

        with patch("time.monotonic", side_effect=lambda: clock[0]):
            pred, trace = run_agent(
                item(),
                CATALOG,
                FakeEnv(),
                Backend([xml("light.list")]),
                soft_deadline=27.5,
            )
        self.assertEqual(pred["tool_calls"], [])
        self.assertEqual(trace["stop_reason"], "soft_deadline")
        self.assertFalse(trace["timed_out"])

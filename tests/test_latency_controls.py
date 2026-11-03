import copy
import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate import cli
from lifemate.native_agent import run_agent
from lifemate.pipeline import run_sample


class Clock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value


class TimedBackend(NativeBackend):
    def __init__(self, replies, clock, durations):
        super().__init__(replies)
        self.clock = clock
        self.durations = iter(durations)

    def complete(self, *args, **kwargs):
        result = super().complete(*args, **kwargs)
        self.clock.value += next(self.durations)
        return result


class LatencyControlTests(unittest.TestCase):
    def test_repeated_read_is_blocked_only_when_enabled(self):
        for enabled, expected in [(False, 2), (True, 1)]:
            env = FakeEnv()
            backend = NativeBackend([xml("light.list"), xml("light.list"), "Finished"])
            prediction, trace = run_agent(
                item(), CATALOG, env, backend, block_repeated_calls=enabled
            )
            self.assertEqual(len(prediction["tool_calls"]), expected)
            self.assertEqual(
                sum(e.get("repeated_call_blocked", False) for e in trace["trace"]),
                int(enabled),
            )
            if enabled:
                observation = json.loads(backend.messages[-1][-1]["content"])
                self.assertFalse(observation["ok"])
                self.assertTrue(observation["not_executed"])

    def test_same_turn_duplicate_write_ignores_argument_order(self):
        catalog = copy.deepcopy(CATALOG)
        catalog["light.set"]["kind"] = "write"
        backend = NativeBackend(
            [
                xml("light.list"),
                xml("light.set", id="l1", power="on")
                + xml("light.set", power="on", id="l1"),
                "Finished",
            ]
        )
        env = FakeEnv()
        prediction, trace = run_agent(
            item(), catalog, env, backend, block_repeated_calls=True
        )
        self.assertEqual(len(prediction["tool_calls"]), 2)
        self.assertEqual(env.power, "on")
        self.assertEqual(
            sum(e.get("repeated_call_blocked", False) for e in trace["trace"]), 1
        )

    def test_changed_arguments_are_not_duplicates(self):
        backend = NativeBackend(
            [
                xml("light.list"),
                xml("light.set", id="l1", power="on"),
                xml("light.set", id="l1", power="off"),
                "Finished",
            ]
        )
        prediction, trace = run_agent(
            item(), CATALOG, FakeEnv(), backend, block_repeated_calls=True
        )
        self.assertEqual(len(prediction["tool_calls"]), 3)
        self.assertFalse(any(e.get("repeated_call_blocked") for e in trace["trace"]))

    def test_guard_state_does_not_leak_across_samples(self):
        for _ in range(2):
            prediction, _ = run_agent(
                item(),
                CATALOG,
                FakeEnv(),
                NativeBackend([xml("light.list"), "Finished"]),
                block_repeated_calls=True,
            )
            self.assertEqual(len(prediction["tool_calls"]), 1)

    def test_soft_stop_preserves_calls_and_requests_text_only(self):
        clock = Clock()
        backend = TimedBackend([xml("light.list"), "Finished"], clock, [25, 1])
        with patch("lifemate.native_agent.time.monotonic", clock):
            prediction, trace = run_agent(
                item(), CATALOG, FakeEnv(), backend, soft_stop_seconds=8
            )
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertFalse(trace["timed_out"])
        self.assertIn("Không gọi thêm công cụ", backend.messages[1][-1]["content"])
        self.assertTrue(trace["trace"][-1]["soft_stop_requested"])

    def test_tool_proposal_after_soft_stop_cannot_execute(self):
        clock = Clock()
        backend = TimedBackend(
            [xml("light.list"), xml("light.set", id="l1", power="on")], clock, [25, 1]
        )
        env = FakeEnv()
        with patch("lifemate.native_agent.time.monotonic", clock):
            prediction, trace = run_agent(
                item(), CATALOG, env, backend, soft_stop_seconds=8
            )
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(env.power, "off")
        self.assertEqual(trace["stop_reason"], "soft_stop")

    def test_threshold_strictness_and_zero_disabled(self):
        for duration, threshold, expected in [
            (22, 8, False),
            (22.01, 8, True),
            (25, 0, False),
        ]:
            clock = Clock()
            backend = TimedBackend(
                [xml("light.list"), "Finished"], clock, [duration, 1]
            )
            with patch("lifemate.native_agent.time.monotonic", clock):
                _, trace = run_agent(
                    item(), CATALOG, FakeEnv(), backend, soft_stop_seconds=threshold
                )
            self.assertEqual(
                any(e.get("soft_stop_requested") for e in trace["trace"]), expected
            )

    def test_timeout_remains_timeout_after_soft_request(self):
        clock = Clock()
        backend = TimedBackend([xml("light.list"), "Finished"], clock, [25, 6])
        with patch("lifemate.native_agent.time.monotonic", clock):
            prediction, trace = run_agent(
                item(), CATALOG, FakeEnv(), backend, soft_stop_seconds=8
            )
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertTrue(trace["timed_out"])

    def test_invalid_threshold_and_non_native_pipeline_rejected(self):
        for seconds in (-1, math.inf, math.nan):
            with self.assertRaises(ValueError):
                run_agent(
                    item(),
                    CATALOG,
                    FakeEnv(),
                    NativeBackend([]),
                    soft_stop_seconds=seconds,
                )
        for options in ({"soft_stop_seconds": 8}, {"block_repeated_calls": True}):
            with self.assertRaises(ValueError):
                run_sample(
                    {},
                    "train",
                    None,
                    CATALOG,
                    FakeEnv(),
                    NativeBackend([]),
                    controller="baseline",
                    **options,
                )


class LatencyCliTests(unittest.TestCase):
    def test_pipeline_flags_and_strict_resume_provenance(self):
        row = {
            "id": "synthetic",
            "audio": "a.wav",
            "audio_text": "Synthetic request",
            "context": item()["context"],
            "history": [],
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "train").mkdir()
            (root / "train/train.jsonl").write_text(json.dumps(row) + "\n")
            for index, flags in enumerate(
                ([], ["--block-repeated-calls"], ["--soft-stop-seconds", "8"])
            ):
                output = root / f"run-{index}.jsonl"
                argv = [
                    "lifemate",
                    "infer",
                    "--root",
                    folder,
                    "--model",
                    folder,
                    "--output",
                    str(output),
                    *flags,
                ]
                backend = NativeBackend(["Finished"])
                factory = Mock(return_value=FakeEnv())
                with (
                    patch("sys.argv", argv),
                    patch("lifemate.cli.select_rows", return_value=[row]),
                    patch("lifemate.cli.tools_from_catalog", return_value=CATALOG),
                    patch("lifemate.cli.declared_budget", return_value={}),
                    patch(
                        "lifemate.cli.load_runtime",
                        return_value=SimpleNamespace(ToolEnv=factory),
                    ),
                    patch(
                        "lifemate.backends.load_backend", return_value=backend
                    ) as load,
                    patch("lifemate.native_agent.run_agent", wraps=run_agent) as native,
                    patch("builtins.print"),
                ):
                    cli.main()
                    factory.assert_called_once()
                    config = json.loads(output.with_suffix(".run.json").read_text())[
                        "config"
                    ]
                    self.assertEqual(
                        config["block_repeated_calls"],
                        "--block-repeated-calls" in flags,
                    )
                    self.assertEqual(
                        config["soft_stop_seconds"],
                        8 if "--soft-stop-seconds" in flags else 0,
                    )
                    self.assertEqual(
                        native.call_args.kwargs.get("block_repeated_calls", False),
                        config["block_repeated_calls"],
                    )
                    self.assertEqual(
                        native.call_args.kwargs.get("soft_stop_seconds", 0),
                        config["soft_stop_seconds"],
                    )
                    argv.extend(["--resume", "--soft-stop-seconds", "9"])
                    load.reset_mock()
                    factory.reset_mock()
                    with self.assertRaisesRegex(
                        ValueError, "provenance mismatch: config"
                    ):
                        cli.main()
                    load.assert_not_called()
                    factory.assert_not_called()

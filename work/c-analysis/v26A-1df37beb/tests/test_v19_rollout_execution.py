import copy
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from submission_runtime import HardWatchdog
from v19_rollout_execution import (
    TrainingRolloutSample,
    attempt_key,
    run_training_attempts,
)
from v19_rollout_sampling import SamplingConfig, TrainingSampler, generation_seed

CATALOG = {
    "synthetic.write": {
        "name": "synthetic.write",
        "parameters": {"type": "object", "properties": {}},
    }
}
ROW = {
    "id": "source",
    "audio_text": "Perform the requested write.",
    "context": {"installed_apps": {"synthetic": {"tools": ["synthetic.write"]}}},
    "label": {"private": "must never reach the model"},
    "history": [],
}


class ScriptedSampler(TrainingSampler):
    def __init__(self):
        super().__init__(
            SimpleNamespace(start_sample=lambda: None),
            SamplingConfig(0.7, 0.95, 40, 193),
            allowed_sources=["source"],
            heldout_sources=["heldout"],
        )
        self.prompts = []

    def complete(self, messages, max_tokens, deadline, tools=None):
        self.prompts.append(copy.deepcopy(messages))
        step = len(self._active["seeds"])
        self._active["seeds"].append(
            generation_seed(193, "source", self._active["attempt"], step)
        )
        if step == 0:
            return "<tool_call><function=synthetic.write></function></tool_call>"
        return "Done"


class SyntheticEnv:
    def __init__(self, sampler, mode="ok"):
        self.calls, self.sampler, self.mode = [], sampler, mode

    def get_tool_calls(self):
        return copy.deepcopy(self.calls)

    def get_state_hash(self):
        return f"state-{len(self.calls)}"

    def validate(self, name, arguments):
        return {"ok": True}

    def call(self, name, arguments):
        self.calls.append({"name": name, "arguments": copy.deepcopy(arguments)})
        if self.mode == "hang" and self.sampler._active["attempt"] == 0:
            time.sleep(10)
        if self.mode == "error":
            raise RuntimeError("synthetic tool failure")
        return {"ok": True, "done": True}


class ScriptedFactory:
    def __init__(self, settings):
        sampler = ScriptedSampler()
        self.handler = TrainingRolloutSample(
            sampler,
            [ROW],
            CATALOG,
            lambda source: SyntheticEnv(sampler, settings.get("mode", "ok")),
            {"source": "state-0"},
        )

    def __call__(self, row, publish):
        return self.handler(row, publish)


class TrainingRolloutTests(unittest.TestCase):
    def test_explicit_controller_flags_preserved_and_hidden_state_options_refused(self):
        flags = {
            "normalize_arguments": False,
            "block_repeated_calls": True,
            "min_generation_seconds": 3.0,
            "contact_ambiguity_guard": True,
            "partial_capability_prompt": True,
        }
        sampler = ScriptedSampler()
        handler = TrainingRolloutSample(
            sampler,
            [ROW],
            CATALOG,
            lambda source: SyntheticEnv(sampler),
            {"source": "state-0"},
            controller_options=flags,
        )
        flags["normalize_arguments"] = True
        with patch("v19_rollout_execution.run_agent") as run:
            run.return_value = (
                {"tool_calls": [], "state_hash": "state-0"},
                {"stop_reason": "final_text"},
            )
            result = handler({"id": "source", "attempt": 0}, lambda x: None)
        self.assertFalse(run.call_args.kwargs["normalize_arguments"])
        self.assertTrue(run.call_args.kwargs["contact_ambiguity_guard"])
        self.assertTrue(run.call_args.kwargs["partial_capability_prompt"])
        self.assertEqual(
            result["trace"]["controller_options"], handler.controller_options
        )
        for options in (
            {"argument_repair_rules": {}},
            {"timeout": 31},
            {"normalize_arguments": 1},
            {"min_generation_seconds": float("nan")},
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                TrainingRolloutSample(
                    sampler,
                    [ROW],
                    CATALOG,
                    lambda source: None,
                    {"source": "state-0"},
                    controller_options=options,
                )

    def make_handler(self, factory=None, row=None, hashes=None):
        sampler = ScriptedSampler()
        envs = []

        def fresh(source):
            env = SyntheticEnv(sampler)
            envs.append(env)
            return env

        return TrainingRolloutSample(
            sampler,
            [row or ROW],
            CATALOG,
            factory or fresh,
            hashes or {"source": "state-0"},
        ), envs

    def test_native_two_attempts_use_fresh_state_visible_input_and_current_calls(self):
        row = copy.deepcopy(ROW)
        row["history"] = [
            {
                "role": "assistant",
                "text": "Already written",
                "tool_calls": [{"name": "synthetic.write", "arguments": {}}],
                "tool_results": [{"ok": True}],
            }
        ]
        handler, envs = self.make_handler(row=row)
        row["audio_text"] = "later input mutation"
        events = []
        outputs = [
            handler({"id": "source", "attempt": i}, events.append) for i in (0, 1)
        ]
        self.assertEqual(len(envs), 2)
        self.assertIsNot(envs[0], envs[1])
        for output in outputs:
            self.assertEqual(len(output["prediction"]["tool_calls"]), 1)
            self.assertEqual(output["prediction"]["state_hash"], "state-1")
            self.assertEqual(output["trace"]["stop_reason"], "final_text")
        self.assertNotEqual(
            outputs[0]["trace"]["sampling"]["seeds"],
            outputs[1]["trace"]["sampling"]["seeds"],
        )
        prompts = json.dumps(handler.sampler.prompts)
        self.assertNotIn("must never reach", prompts)
        self.assertNotIn("later input mutation", prompts)
        self.assertIn("Historical actions already applied", prompts)
        self.assertEqual(
            events[-1]["tool_calls"], outputs[-1]["prediction"]["tool_calls"]
        )
        with self.assertRaises(ValueError):
            handler({"id": "source", "attempt": 0}, events.append)

    def test_refuse_heldout_unregistered_fields_and_changed_or_reused_env(self):
        handler, envs = self.make_handler()
        for row in (
            {"id": "heldout", "attempt": 0},
            {"id": "source", "attempt": 2},
            {"id": "source", "attempt": True},
            {"id": "source", "attempt": 0, "label": {}},
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                handler(row, lambda x: None)
        self.assertFalse(envs)
        bad, _ = self.make_handler(hashes={"source": "different"})
        with self.assertRaisesRegex(ValueError, "initial state"):
            bad({"id": "source", "attempt": 0}, lambda x: None)
        env = SyntheticEnv(handler.sampler)
        reused, _ = self.make_handler(factory=lambda source: env)
        reused({"id": "source", "attempt": 0}, lambda x: None)
        env.calls.clear()
        with self.assertRaisesRegex(ValueError, "reused"):
            reused({"id": "source", "attempt": 1}, lambda x: None)

    def test_watchdog_preserves_pending_call_then_runs_independent_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [{"id": "source", "attempt": i} for i in (0, 1)]
            worker = HardWatchdog(ScriptedFactory, {"mode": "hang"}, seconds=0.5)
            outputs = run_training_attempts(worker, rows, tmp)
            failed, completed = outputs
            self.assertEqual(failed["trace"]["stop_reason"], "hard_timeout")
            self.assertEqual(len(failed["prediction"]["tool_calls"]), 1)
            self.assertIsNone(failed["prediction"]["state_hash"])
            self.assertFalse(failed["trace"]["tool_completion_known"])
            self.assertEqual(completed["prediction"]["state_hash"], "state-1")
            self.assertIsNone(worker.process)
            for row, output in zip(rows, outputs):
                folder = Path(tmp) / attempt_key(row["id"], row["attempt"])
                self.assertEqual(
                    json.loads((folder / "outcome.json").read_text()), output
                )
            with self.assertRaises(FileExistsError):
                run_training_attempts(worker, rows, tmp)

    def test_tool_error_retains_actual_calls_and_is_not_a_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker = HardWatchdog(ScriptedFactory, {"mode": "error"}, seconds=2)
            result = run_training_attempts(
                worker, [{"id": "source", "attempt": 0}], tmp
            )[0]
            self.assertEqual(result["trace"]["stop_reason"], "tool_error")
            self.assertTrue(result["trace"]["execution_error"])
            self.assertEqual(len(result["prediction"]["tool_calls"]), 1)

    @unittest.skipUnless(os.environ.get("LIFEMATE_DATA_ROOT"), "official runtime")
    def test_real_toolenv_is_created_once_per_attempt_without_label_access(self):
        from lifemate.data import load_runtime

        runtime = load_runtime(Path(os.environ["LIFEMATE_DATA_ROOT"]), "train")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "train/train_environment/source"
            folder.mkdir(parents=True)
            initial = {"_meta": {"tools": [], "current_time": "2026-01-01T00:00:00"}}
            (folder / "state.json").write_text(json.dumps(initial))
            calls = []

            def factory(source):
                calls.append(source)
                return runtime.ToolEnv("train", source, root=root)

            handler, _ = self.make_handler(
                factory=factory, hashes={"source": runtime.state_hash(initial)}
            )
            for attempt in (0, 1):
                output = handler({"id": "source", "attempt": attempt}, lambda x: None)
                self.assertEqual(output["prediction"]["tool_calls"], [])
                self.assertEqual(
                    output["prediction"]["state_hash"], runtime.state_hash(initial)
                )
            self.assertEqual(calls, ["source", "source"])


if __name__ == "__main__":
    unittest.main()

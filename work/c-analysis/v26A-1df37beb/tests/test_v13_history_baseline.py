"""Artificial history-boundary, unchanged-controller and parent-watchdog checks."""

import copy
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import v13_history_baseline as history
from submission_runtime import HardWatchdog, RecordedEnvironment
from test_fewshot import Tokenizer
from test_native_agent import xml
from test_submission_runtime import SyntheticEnv
from test_v13_task_baseline import CALL, CATALOG

from lifemate import backends, fewshot
from lifemate.native_agent import build_messages


def row(ident="fixture", request="Change the named item."):
    return {
        "id": ident,
        "audio_text": request,
        "context": {"installed_apps": {"synthetic": {"tools": ["synthetic.write"]}}},
        "history": [{"role": "user", "text": "The exact name is fixture."}],
    }


class ArtificialHistoryTask:
    def __init__(self, settings):
        self.pins = settings["input_sha256_by_id"]

    def __call__(self, value, publish):
        history.validate_input(value, self.pins)
        env = RecordedEnvironment(SyntheticEnv(), publish)
        env.call(CALL["name"], CALL["arguments"])
        if value["audio_text"] == "timeout":
            time.sleep(5)
        return {
            "prediction": {
                "tool_calls": env.get_tool_calls(),
                "state_hash": env.get_state_hash(),
            },
            "trace": {
                "trace": [{"executed": CALL}],
                "timed_out": False,
                "execution_error": False,
            },
        }


class ArtificialBackend:
    tokenizer = Tokenizer()
    context_limit = 16384
    last_finish_reason = "stop"

    def start_sample(self):
        self.steps = 0

    def complete(self, messages, tools=None, **kwargs):
        backends.render_chat(
            self.tokenizer,
            messages,
            tools=tools,
            tokenize=True,
            add_generation_prompt=True,
        )
        self.steps += 1
        return xml(CALL["name"], **CALL["arguments"]) if self.steps == 1 else "Done."


class HistoryBaselineTests(unittest.TestCase):
    def test_exact_history_and_hash_boundary_rejects_omitted_altered_multiple_tool_or_extra_fields(
        self,
    ):
        good = row()
        pins = {good["id"]: history.row_sha(good)}
        history.validate_input(good, pins)
        invalid = []
        for turns in (
            [],
            good["history"] * 2,
            [{"role": "tool", "text": "fabricated"}],
            [{"role": "assistant", "text": "fabricated"}],
            [{"role": "user", "text": "changed"}],
            [{"role": "user", "text": "fixture", "tool_results": []}],
        ):
            invalid.append({**good, "history": turns})
        invalid.extend(
            [
                {**good, "target_id": "secret"},
                {**good, "audio_text": "changed"},
                {**good, "id": "other"},
                {**good, "context": {}},
            ]
        )
        for bad in invalid:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                history.validate_input(bad, pins)
        with self.assertRaises(ValueError):
            history.HistoryTaskSample({"input_sha256_by_id": pins, "references": []})

    def test_native_history_render_after_demos_and_missing_or_reordered_antecedent(
        self,
    ):
        value = row()
        messages = build_messages(
            {
                "request": value["audio_text"],
                "context": value["context"],
                "history": value["history"],
            }
        )
        demo = {"messages": [{"role": "user", "content": "Independent demo"}]}
        injected = fewshot.inject(messages, [demo])
        result = history.history_evidence(injected, value)
        self.assertLess(result["history_index"], result["request_index"])
        for bad in (
            messages[:1] + messages[2:],
            [messages[0], messages[2], messages[1]],
            messages + [messages[1]],
        ):
            with self.assertRaises(ValueError):
                history.history_evidence(bad, value)

    def test_real_inherited_controller_and_renderer_with_one_artificial_environment(
        self,
    ):
        value, created, progress = row(), [], []

        def environment(*args, **kwargs):
            env = SyntheticEnv()
            created.append(env)
            return env

        worker = history.HistoryTaskSample.__new__(history.HistoryTaskSample)
        worker.input_pins = {value["id"]: history.row_sha(value)}
        worker.root = Path("artificial")
        worker.runtime = SimpleNamespace(ToolEnv=environment)
        worker.catalog = {
            CALL["name"]: {
                **CATALOG[CALL["name"]],
                "name": CALL["name"],
                "description": "Artificial fixture",
                "parameters": {"properties": {"value": {"type": "string"}}},
            }
        }
        worker.bank = SimpleNamespace(
            candidates=lambda *args: [], pin={"artificial": True}
        )
        worker.backend = ArtificialBackend()
        result = worker(value, progress.append)
        self.assertEqual(len(created), 1)
        self.assertEqual(result["prediction"]["tool_calls"], [CALL])
        self.assertEqual(result["prediction"]["state_hash"], "synthetic-state-1")
        self.assertEqual(len(result["trace"]["history_audit"]), 2)
        self.assertEqual(len(result["trace"]["prompt_audit"]), 2)
        self.assertTrue(any(p.get("history_audit") for p in progress))
        self.assertFalse(result["trace"].get("execution_error"))
        self.assertEqual(
            history.baseline.validate_input.__module__, history.baseline.__name__
        )

    def test_omission_is_protocol_failure_before_generation(self):
        value = row()
        worker = history.HistoryTaskSample.__new__(history.HistoryTaskSample)
        worker.input_pins = {value["id"]: history.row_sha(value)}
        bad = copy.deepcopy(value)
        bad["history"] = []
        with self.assertRaises(ValueError):
            worker(bad, lambda _: None)

    def test_parent_watchdog_preserves_actual_calls_for_success_and_timeout(self):
        values = [row("success"), row("timeout", "timeout")]
        with tempfile.TemporaryDirectory() as tmp:
            watchdog = HardWatchdog(
                ArtificialHistoryTask,
                {"input_sha256_by_id": {v["id"]: history.row_sha(v) for v in values}},
                seconds=0.3,
            )
            try:
                outputs = [
                    watchdog.run(value, Path(tmp) / str(i))
                    for i, value in enumerate(values)
                ]
            finally:
                watchdog.close()
        references = [
            {
                "id": v["id"],
                "tool_calls": [CALL],
                "state_hash": "synthetic-state-1",
                "app": "synthetic",
            }
            for v in values
        ]
        report = history.baseline.score_rows(
            references,
            [r["prediction"] for r in outputs],
            [r["trace"] for r in outputs],
            CATALOG,
        )
        self.assertEqual(report["score"], 50)
        self.assertEqual(report["timeouts"], 1)
        self.assertEqual(outputs[1]["prediction"]["tool_calls"], [CALL])
        self.assertTrue(outputs[1]["trace"]["actual_calls_complete"])

    def test_scorer_and_old_empty_history_validator_unchanged(self):
        with (
            patch.object(
                history.baseline,
                "load_runtime",
                side_effect=AssertionError("No real environment"),
            ),
            self.assertRaises(ValueError),
        ):
            history.baseline.validate_input(row())
        self.assertEqual(
            history.baseline.score_rows.__module__, history.baseline.__name__
        )


if __name__ == "__main__":
    unittest.main()

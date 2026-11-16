import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import test_audio_pipeline
from r11_asr_agent import GuardedASRSample, alternative_evidence, visible_row
from test_baseline import CATALOG, FakeEnv
from test_native_agent import NativeBackend, xml
from test_r11_asr_alternatives import FakeModel

from lifemate import native_agent, pipeline
from lifemate.data import make_input


class Speech:
    def __init__(self, alternative="ASR_alternative"):
        self.paths = []
        self.model = FakeModel([alternative])

    def transcribe(self, path, deadline=None):
        self.paths.append((path.name, deadline))
        return "ASR_" + path.stem


class ASRAgentTests(unittest.TestCase):
    def setUp(self):
        self.audio = test_audio_pipeline.AudioTests()
        self.row = self.audio.row()

    def test_visible_boundary_removes_gold_without_mutating_historical_actions(self):
        self.row["context"]["installed_apps"]["light"]["state"] = "SECRET_STATE"
        self.row["history"][1].update(
            tool_calls=[{"name": "light.list", "arguments": {}}],
            tool_results=[{"id": "lamp"}],
            label="secret",
        )
        before = copy.deepcopy(self.row)
        result = visible_row(self.row)
        self.assertEqual(self.row, before)
        self.assertNotIn("SECRET", json.dumps(result))
        self.assertNotIn("label", json.dumps(result))
        self.assertEqual(
            result["history"][1]["tool_calls"], before["history"][1]["tool_calls"]
        )
        self.assertEqual(
            result["history"][1]["tool_results"], before["history"][1]["tool_results"]
        )

    def test_live_history_primary_query_and_actual_calls_preserved(self):
        class Bank:
            def __init__(self):
                self.pin = {"v11_policy": "mmr_quota"}

            def candidates(self, item, allowed, source):
                self.item = copy.deepcopy(item)
                return []

        with tempfile.TemporaryDirectory() as root:
            self.audio.make_files(root)
            bank, speech, env = Bank(), Speech(), FakeEnv()
            backend = NativeBackend([xml("light.list"), ""])
            backend.context_limit = 100000
            backend.tokenizer = SimpleNamespace(
                chat_template="<tool_call><function=name><parameter=value>",
                apply_chat_template=lambda messages, **kwargs: list(
                    range(len(json.dumps(messages)))
                ),
            )
            with alternative_evidence(True, lambda _: None) as evidence:
                prediction, trace, mapping = pipeline.run_sample(
                    visible_row(self.row),
                    "train",
                    root,
                    CATALOG,
                    env,
                    backend,
                    controller="native",
                    asr=speech,
                    fewshot_bank=bank,
                )
            self.assertEqual([p[0] for p in speech.paths], ["past.wav", "final.wav"])
            self.assertEqual(speech.paths[0][1], speech.paths[1][1])
            self.assertEqual(bank.item["request"], "ASR_final")
            self.assertEqual(mapping["audio/final.wav"], "ASR_final")
            self.assertEqual(evidence["alternatives"], ["ASR_alternative"])
            self.assertIn("ASR_alternative", json.dumps(backend.messages))
            self.assertNotIn("SECRET", json.dumps(backend.messages))
            self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(prediction["tool_calls"]), 1)
            self.assertFalse(trace["timed_out"])
            self.assertEqual(len(speech.model.calls), 1)

    def test_empty_duplicate_and_control_leave_messages_unchanged(self):
        with tempfile.TemporaryDirectory() as root:
            self.audio.make_files(root)
            for enabled, text in [
                (False, "different"),
                (True, ""),
                (True, "ASR_final!"),
            ]:
                speech = Speech(text)
                with alternative_evidence(enabled, lambda _: None) as evidence:
                    mapping, _ = pipeline.transcribe_row(
                        visible_row(self.row), root, "train", speech, deadline=10**12
                    )
                    item = make_input(visible_row(self.row), "train", mapping)
                    messages = native_agent.build_messages(item)
                self.assertEqual(messages, native_agent.build_messages(item))
                self.assertEqual(evidence["alternatives"], [])
                self.assertEqual(len(speech.model.calls), int(enabled))

    def test_extra_decode_deadline_before_and_after_has_no_fallback(self):
        original = pipeline.transcribe_row
        with tempfile.TemporaryDirectory() as root:
            self.audio.make_files(root)
            for times, expected in [([31], 0), ([0, 0, 31, 31], 1)]:
                speech = Speech()
                values = iter(times)
                with (
                    self.assertRaises(TimeoutError),
                    alternative_evidence(True, lambda _: None, clock=values.__next__),
                ):
                    pipeline.transcribe_row(
                        self.row, root, "train", speech, deadline=30
                    )
                self.assertIs(pipeline.transcribe_row, original)
                self.assertEqual(len(speech.model.calls), expected)

    def test_hook_restoration_and_sample_evidence_does_not_leak(self):
        before = pipeline.transcribe_row, native_agent.build_messages
        with (
            self.assertRaises(RuntimeError),
            alternative_evidence(True, lambda _: None) as evidence,
        ):
            evidence["alternatives"] = ["previous"]
            raise RuntimeError("stop")
        self.assertEqual((pipeline.transcribe_row, native_agent.build_messages), before)
        with alternative_evidence(True, lambda _: None) as evidence:
            self.assertEqual(evidence["alternatives"], [])

    def test_handler_creates_one_environment_and_records_actual_calls(self):
        with tempfile.TemporaryDirectory() as root:
            self.audio.make_files(root)
            handler = GuardedASRSample.__new__(GuardedASRSample)
            env = FakeEnv()
            handler.runtime = SimpleNamespace(ToolEnv=Mock(return_value=env))
            handler.initial_hashes = {self.row["id"]: env.get_state_hash()}
            handler.root, handler.catalog = Path(root), CATALOG
            handler.asr, handler.seed_setter = Speech(), lambda _: None
            handler.backend = NativeBackend([xml("light.list"), ""])
            handler.config = {"controller": "native", "timeout": 30}
            handler.pin = {"v11_policy": "mmr_quota"}
            progress = []
            result = handler({**self.row, "_arm": "alternative"}, progress.append)
            handler.runtime.ToolEnv.assert_called_once()
            self.assertEqual(result["prediction"]["tool_calls"], env.get_tool_calls())
            self.assertEqual(progress[-1]["tool_calls"], env.get_tool_calls())
            self.assertEqual(result["trace"]["r6_arm"], "alternative")
            self.assertEqual(
                result["trace"]["r6_asr_alternative"]["status"], "distinct"
            )

    def test_unknown_arm_is_rejected_before_environment(self):
        handler = GuardedASRSample.__new__(GuardedASRSample)
        with self.assertRaisesRegex(ValueError, "Unregistered"):
            handler({"_arm": "oracle"}, lambda _: None)


if __name__ == "__main__":
    unittest.main()

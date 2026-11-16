import json
import tempfile
import time
import unittest
from pathlib import Path

from test_baseline import CATALOG, FakeEnv, ScriptedBackend, item

from lifemate.agent import build_messages, run_agent, validate_references
from lifemate.asr import audio_path, audio_references, edit_distance, evaluate_asr_train
from lifemate.data import declared_budget
from lifemate.pipeline import run_sample


class AudioTests(unittest.TestCase):
    def row(self):
        return {
            "id": "example",
            "audio": "audio/final.wav",
            "audio_text": "SECRET_GOLD",
            "context": {
                "installed_apps": {"light": {"tools": ["light.list", "light.set"]}}
            },
            "history": [
                {
                    "role": "user",
                    "audio": "audio/past.wav",
                    "audio_text": "SECRET_PAST",
                },
                {"role": "assistant", "text": "Đã ghi nhận"},
            ],
            "label": {"secret": "LABEL"},
        }

    def make_files(self, root):
        folder = Path(root) / "train/audio"
        folder.mkdir(parents=True)
        (folder / "final.wav").touch()
        (folder / "past.wav").touch()

    def test_audio_paths_reject_state_files_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as root:
            self.make_files(root)
            self.assertEqual(
                audio_path(root, "train", "audio/final.wav").name, "final.wav"
            )
            for path in [
                "train_environment/x/state.json",
                "../outside.wav",
                "audio/../../x.wav",
            ]:
                with self.subTest(path=path), self.assertRaises(ValueError):
                    audio_path(root, "train", path)
            outside = Path(root) / "outside.wav"
            outside.touch()
            (Path(root) / "train/audio/link.wav").symlink_to(outside)
            with self.assertRaises(ValueError):
                audio_path(root, "train", "audio/link.wav")

    def test_live_audio_covers_history_without_gold_fallback(self):
        class Speech:
            def __init__(self):
                self.paths = []

            def transcribe(self, path, deadline=None):
                self.paths.append(path.name)
                return "ASR_" + path.stem

        with tempfile.TemporaryDirectory() as root:
            self.make_files(root)
            speech = Speech()
            backend = ScriptedBackend(['{"done":true}'])
            env = FakeEnv()
            pred, trace, mapping = run_sample(
                self.row(), "train", root, CATALOG, env, backend, asr=speech
            )
            self.assertEqual(speech.paths, ["past.wav", "final.wav"])
            self.assertEqual(set(mapping), {"audio/past.wav", "audio/final.wav"})
            messages = json.dumps(backend.messages)
            self.assertNotIn("SECRET_", messages)
            self.assertNotIn("LABEL", messages)
            self.assertIn("ASR_past", messages)
            self.assertIn("ASR_final", messages)
            self.assertEqual(trace["timing_scope"], "audio-history-plus-agent")
            self.assertEqual(pred["tool_calls"], [])

    def test_asr_failure_and_deadline_do_not_execute_agent(self):
        class Failed:
            def transcribe(self, *args, **kwargs):
                raise ValueError("ASR failed")

        class Slow:
            def transcribe(self, *args, **kwargs):
                time.sleep(0.01)
                return "recognized"

        with tempfile.TemporaryDirectory() as root:
            self.make_files(root)
            for speech, timeout in [(Failed(), 30), (Slow(), 0.001)]:
                backend = ScriptedBackend([])
                pred, trace, _ = run_sample(
                    self.row(),
                    "train",
                    root,
                    CATALOG,
                    FakeEnv(),
                    backend,
                    asr=speech,
                    timeout=timeout,
                )
                self.assertEqual(backend.messages, [])
                self.assertEqual(pred["tool_calls"], [])
                self.assertTrue(trace["execution_error"] or trace["timed_out"])

    def test_metrics_include_history_and_keep_missing_predictions_visible(self):
        row = self.row()
        refs = {
            row["audio"]: row["audio_text"],
            row["history"][0]["audio"]: row["history"][0]["audio_text"],
        }
        metrics = evaluate_asr_train([row], refs)
        self.assertEqual(metrics["audio_files"], 2)
        self.assertEqual(metrics["wer"], 0)
        self.assertEqual(metrics["cer"], 0)
        with self.assertRaises(TypeError):
            evaluate_asr_train([row], {})
        self.assertEqual(edit_distance(["a", "b"], ["a", "x", "b"]), 1)
        self.assertEqual(audio_references(row), ["audio/past.wav", "audio/final.wav"])

    def test_default_preserves_control_and_batch_execution_is_opt_in(self):
        catalog = json.loads(json.dumps(CATALOG))
        catalog["light.set"]["kind"] = "write"
        calls = [
            {"name": "light.set", "arguments": {"id": "l1", "power": "on"}},
            {"name": "light.set", "arguments": {"id": "l2", "power": "off"}},
        ]
        for controller, count in [
            (None, 0),
            ("batch-reference", 2),
            ("batch-turns", 2),
        ]:
            with self.subTest(controller=controller):
                backend = ScriptedBackend([json.dumps(calls), '{"done":true}'])
                kwargs = {} if controller is None else {"controller": controller}
                pred, trace, _ = run_sample(
                    self.row(), "train", ".", catalog, FakeEnv(), backend, **kwargs
                )
                self.assertEqual(len(pred["tool_calls"]), count)
                self.assertEqual(trace["controller"], controller or "baseline")
                self.assertFalse(trace["execution_error"])
                roles = [m["role"] for m in backend.messages[0]]
                self.assertEqual("assistant" in roles, controller != "batch-reference")

    def test_invalid_controller_fails_before_inference(self):
        backend = ScriptedBackend([])
        with self.assertRaises(ValueError):
            run_sample(
                self.row(),
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                backend,
                controller="unknown",
            )
        self.assertEqual(backend.messages, [])


class GroundingTests(unittest.TestCase):
    def test_truncated_prose_is_not_a_completion_signal(self):
        class Truncated(ScriptedBackend):
            def complete(self, *args, **kwargs):
                result = super().complete(*args, **kwargs)
                self.last_finish_reason = "length" if result == "Đã làm" else "stop"
                return result

        backend = Truncated(
            ['{"name":"light.list","arguments":{}}', "Đã làm", '{"done":true}']
        )
        pred, trace = run_agent(item(), CATALOG, FakeEnv(), backend)
        self.assertEqual(trace["stop_reason"], "done")
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertIn("validation_error", trace["trace"][1])

    def test_declared_budgets_enforce_strict_boundaries(self):
        with tempfile.TemporaryDirectory() as root:
            lm = Path(root) / "lm"
            asr = Path(root) / "asr"
            lm.mkdir()
            asr.mkdir()

            def write(path, n):
                (path / "download-manifest.json").write_text(
                    json.dumps({"base_parameter_count": n})
                )

            write(lm, 4_659_865_088)
            write(asr, 938_008_576)
            self.assertEqual(
                declared_budget(lm, asr)["declared_parameters"], 5_597_873_664
            )
            write(lm, 5_000_000_000)
            with self.assertRaises(ValueError):
                declared_budget(lm, asr)
            write(lm, 4_000_000_000)
            write(asr, 2_000_000_000)
            with self.assertRaises(ValueError):
                declared_budget(lm, asr)

    def test_plain_completion_after_write_does_not_repeat_action(self):
        backend = ScriptedBackend(
            ['{"name":"light.set","arguments":{"id":"l1","power":"on"}}', "Đã bật đèn."]
        )
        pred, trace = run_agent(item(), CATALOG, FakeEnv(), backend)
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertEqual(trace["stop_reason"], "final_text")

    def test_ask_missing_info_ends_turn(self):
        backend = ScriptedBackend(
            [
                '{"name":"sys.ask_missing_info","arguments":{"tool_name":"light.set","params":["id"]}}'
            ]
        )
        pred, trace = run_agent(item(), CATALOG, FakeEnv(), backend)
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertEqual(trace["stop_reason"], "ask_missing_info")

    def test_unknown_id_blocked_then_lookup_allows_write(self):
        catalog = json.loads(json.dumps(CATALOG))
        catalog["light.set"]["parameters"]["properties"]["id"]["x-ref"] = (
            "light.devices"
        )
        backend = ScriptedBackend(
            [
                '{"name":"light.set","arguments":{"id":"invented","power":"on"}}',
                '{"name":"light.list","arguments":{}}',
                '{"name":"light.set","arguments":{"id":"l1","power":"on"}}',
                '{"done":true}',
            ]
        )
        pred, trace = run_agent(item(), catalog, FakeEnv(), backend)
        self.assertEqual(len(pred["tool_calls"]), 2)
        self.assertEqual(pred["state_hash"], "on")
        self.assertIn("Ungrounded reference", trace["trace"][0]["validation_error"])

    def test_reference_from_user_text_accepted_but_substring_is_not(self):
        catalog = {"x": {"parameters": {"properties": {"id": {"x-ref": "items"}}}}}
        validate_references("x", {"id": "ref_12"}, catalog, {"chọn ref_12 nhé"})
        with self.assertRaises(ValueError):
            validate_references("x", {"id": "ref_12"}, catalog, {"ref_123"})

    def test_history_is_reference_data_not_assistant_demonstrations(self):
        x = item()
        x["history"] = [
            {"role": "user", "text": "old request"},
            {"role": "assistant", "text": "old response", "tool_calls": []},
        ]
        messages = build_messages(x, [])
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        self.assertTrue(messages[-1]["content"].endswith(x["request"]))
        self.assertIn('"history_reference"', messages[-1]["content"])
        self.assertIn("old response", messages[-1]["content"])


if __name__ == "__main__":
    unittest.main()

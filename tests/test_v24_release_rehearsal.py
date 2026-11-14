import contextlib
import functools
import io
import json
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from test_baseline import CATALOG, FakeEnv, item
from v22_release_entrypoint import ReleaseSession
from v22_release_model import ReleaseSample
from v22_release_runtime import ReleaseWatchdog

from lifemate.data import make_input


def asr_callback(paths):
    if paths[0].stem == "slow":
        time.sleep(10)
    if paths[0].stem == "broken":
        raise ValueError("Injected unreadable audio")
    return ["Switch on the light" for _ in paths]


def llm_callback(messages, max_tokens, deadline, tools=None):
    if any(message["role"] == "tool" for message in messages):
        return "Finished"
    return '<tool_call>{"name":"light.set","arguments":{"id":"l1","power":"on"}}</tool_call>'


def environment_factory(sample_id):
    return FakeEnv()


class RehearsalHookTests(unittest.TestCase):
    def test_empty_history_keeps_valid_current_request_in_real_release_pipeline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            split = root / "public_test"
            (split / "audio").mkdir(parents=True)
            (split / "public_test_tools_catalog.json").write_text(
                json.dumps({"apps": [{"tools": list(CATALOG.values())}]})
            )
            row = {
                "id": "missing-history",
                "audio": "audio/current.wav",
                "context": item()["context"],
                "history": [{"role": "user", "audio": "audio/absent.wav"}],
            }
            settings = {
                "root": str(root),
                "split": "public_test",
                "config": {
                    "controller": "native",
                    "timeout": 30,
                    "max_steps": 3,
                    "max_tokens": 256,
                    "context_limit": 16384,
                    "min_generation_seconds": 0,
                },
            }
            prompts = []

            def llm(messages, max_tokens, deadline, tools=None):
                prompts.append(messages)
                return llm_callback(messages, max_tokens, deadline, tools)

            sample = ReleaseSample(
                settings, asr=lambda paths: ["", "Switch on the light"], llm=llm
            )
            sample.sample_environment = lambda *_: FakeEnv()
            result = sample(row, lambda *_: None)
            self.assertEqual(result["prediction"]["state_hash"], "on")
            self.assertEqual(len(result["prediction"]["tool_calls"]), 1)
            self.assertNotIn("input_error", result["trace"])
            self.assertIn("Switch on the light", json.dumps(prompts[0]))

            mapping = {"audio/absent.wav": "", "audio/current.wav": "current"}
            with self.assertRaisesRegex(ValueError, "Missing ASR transcript"):
                make_input(row, "public_test", mapping)
            visible = make_input(
                row, "public_test", mapping, allow_empty_transcripts=True
            )
            self.assertEqual(visible["history"], [{"role": "user", "text": ""}])
            self.assertEqual(visible["request"], "current")
            mapping["audio/current.wav"] = ""
            self.assertEqual(
                make_input(row, "public_test", mapping, allow_empty_transcripts=True)[
                    "request"
                ],
                "",
            )
            del mapping["audio/absent.wav"]
            with self.assertRaisesRegex(ValueError, "Missing ASR transcript"):
                make_input(row, "public_test", mapping, allow_empty_transcripts=True)

    def test_bad_hook_pair_is_rejected_before_loading_models(self):
        with self.assertRaisesRegex(ValueError, "both ASR and LLM"):
            ReleaseSample({}, asr=asr_callback)

    def test_real_pipeline_recovers_after_callback_error_and_hard_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            split = root / "public_test"
            (split / "audio").mkdir(parents=True)
            (split / "public_test_tools_catalog.json").write_text(
                json.dumps({"apps": [{"tools": list(CATALOG.values())}]})
            )
            rows = []
            for name in ("broken", "slow", "good"):
                (split / "audio" / (name + ".wav")).touch()
                rows.append(
                    {
                        "id": name,
                        "audio": "audio/" + name + ".wav",
                        "context": item()["context"],
                        "history": [],
                    }
                )
            settings = {
                "root": str(root),
                "split": "public_test",
                "config": {
                    "controller": "native",
                    "timeout": 30,
                    "max_steps": 3,
                    "max_tokens": 256,
                    "context_limit": 16384,
                    "min_generation_seconds": 0,
                },
            }
            factory = functools.partial(
                ReleaseSample, asr=asr_callback, llm=llm_callback
            )
            worker = ReleaseWatchdog(
                factory, settings, environment_factory, seconds=0.7, startup=30
            )
            output = root / "submission.jsonl"
            session = ReleaseSession(worker, output, {"cpu_smoke": False}, {})
            session.rows = rows
            with contextlib.redirect_stdout(io.StringIO()):
                session.predict(include_time=True)
            predictions = [json.loads(line) for line in output.read_text().splitlines()]
            traces = [
                json.loads(line)
                for line in output.with_suffix(".traces.jsonl").read_text().splitlines()
            ]
            self.assertEqual(
                [row["id"] for row in predictions], ["broken", "slow", "good"]
            )
            self.assertTrue(
                all(
                    set(row) == {"id", "tool_calls", "state_hash", "time"}
                    for row in predictions
                )
            )
            self.assertTrue(traces[1]["watchdog_fired"])
            self.assertLess(traces[1]["elapsed_seconds"], 2)
            self.assertEqual(predictions[0]["state_hash"], "off")
            self.assertEqual(predictions[1]["tool_calls"], [])
            self.assertEqual(predictions[2]["state_hash"], "on")
            self.assertEqual(len(predictions[2]["tool_calls"]), 1)

    def test_omitted_hooks_keep_normal_model_construction(self):
        with (
            patch("v22_release_model.seed_everything"),
            patch.dict(
                "sys.modules",
                {"torch": types.SimpleNamespace(set_num_threads=lambda _: None)},
            ),
            patch("v22_release_model.tools_from_catalog", return_value={}),
            patch("v22_release_model.MergedBackend") as backend,
            patch("v22_release_model.BatchedASR") as asr,
        ):
            settings = {
                "root": ".",
                "split": "public_test",
                "config": {},
                "cpu_smoke": True,
                "model": "llm",
                "asr_model": "asr",
                "asr_kind": "whisper",
            }
            ReleaseSample(settings)
            backend.assert_called_once_with("llm", cpu=True)
            asr.assert_called_once_with("asr", "whisper", cpu=True, release_audio=True)


if __name__ == "__main__":
    unittest.main()

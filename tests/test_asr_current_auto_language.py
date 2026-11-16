import contextlib
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from submission_entrypoint import runtime_config
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.asr import TransformersASR, transcribe_row
from lifemate.pipeline import run_sample


class AutoLanguageSpeech:
    supports_auto_language = True

    def __init__(self):
        self.calls = []

    def transcribe(self, path, **kwargs):
        self.calls.append((path.name, kwargs))
        return path.stem


class CurrentAutoLanguageTests(unittest.TestCase):
    def test_only_current_audio_gets_automatic_language_and_shared_deadline(self):
        row = {
            "audio": "audio/current.wav",
            "history": [{"role": "user", "audio": "audio/history.wav"}],
            "audio_text": "DO_NOT_READ_GOLD",
        }
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "train/audio"
            folder.mkdir(parents=True)
            for name in ("current.wav", "history.wav"):
                (folder / name).touch()
            backend = AutoLanguageSpeech()
            mapping, segments = transcribe_row(
                row, tmp, "train", backend, deadline=99, current_auto_language=True
            )
        self.assertEqual(
            backend.calls,
            [
                ("history.wav", {"deadline": 99}),
                ("current.wav", {"deadline": 99, "automatic_language": True}),
            ],
        )
        self.assertEqual([s["automatic_language"] for s in segments], [False, True])
        self.assertNotIn("DO_NOT_READ_GOLD", str((mapping, segments, backend.calls)))

    def test_greedy_default_does_not_add_backend_arguments_or_trace_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "train/audio"
            folder.mkdir(parents=True)
            (folder / "one.wav").touch()
            backend = AutoLanguageSpeech()
            _, segments = transcribe_row(
                {"audio": "audio/one.wav"}, tmp, "train", backend
            )
        self.assertEqual(backend.calls, [("one.wav", {"deadline": None})])
        self.assertNotIn("automatic_language", segments[0])

    def test_unsupported_backend_and_non_boolean_flag_are_rejected(self):
        for backend, flag in [(object(), True), (AutoLanguageSpeech(), 2)]:
            with self.assertRaises(ValueError):
                transcribe_row({}, ".", "train", backend, current_auto_language=flag)
        with self.assertRaisesRegex(ValueError, "live ASR"):
            run_sample({}, "train", ".", {}, None, None, asr_current_auto_language=True)

    def test_runtime_flag_is_boolean_and_preserved(self):
        self.assertTrue(
            runtime_config({"asr_current_auto_language": True})[
                "asr_current_auto_language"
            ]
        )
        with self.assertRaises(ValueError):
            runtime_config({"asr_current_auto_language": 2})

    def test_live_pipeline_uses_current_auto_language_and_actual_calls_only(self):
        row = {
            "id": "synthetic",
            "audio": "audio/current.wav",
            "audio_text": "FORBIDDEN_GOLD",
            "label": {"hidden": "FORBIDDEN_LABEL"},
            "history": [{"role": "user", "audio": "audio/history.wav"}],
            "context": item()["context"],
        }
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "train/audio"
            folder.mkdir(parents=True)
            for name in ("history.wav", "current.wav"):
                (folder / name).touch()
            speech = AutoLanguageSpeech()
            backend = NativeBackend(
                [xml("light.list"), xml("light.set", id="l1", power="on"), ""]
            )
            env = FakeEnv()
            pred, trace, mapping = run_sample(
                row,
                "train",
                tmp,
                CATALOG,
                env,
                backend,
                asr=speech,
                asr_current_auto_language=True,
                controller="native",
            )
        self.assertEqual(pred["tool_calls"], env.get_tool_calls())
        self.assertEqual(len(pred["tool_calls"]), 2)
        self.assertFalse(trace["execution_error"])
        self.assertFalse(trace["timed_out"])
        self.assertEqual(trace["timing_scope"], "audio-history-plus-agent")
        self.assertEqual(
            [s["automatic_language"] for s in trace["asr_segments"]], [False, True]
        )
        self.assertEqual(mapping[row["audio"]], "current")
        self.assertNotIn("FORBIDDEN_", str(backend.messages))

    def test_automatic_language_is_per_call_and_preserves_greedy_deadlines(self):
        class Inputs(dict):
            def to(self, *args):
                return self

        sample = TransformersASR.__new__(TransformersASR)
        sample.language, sample.max_tokens = "Vietnamese", 256
        sample.processor = Mock()
        sample.processor.apply_chat_template.return_value = "prefix"
        sample.processor.return_value = Inputs(input_ids=np.array([[1, 2, 3]]))
        sample.processor.decode.return_value = "synthetic transcript"
        sample.model = types.SimpleNamespace(
            device="cpu",
            dtype="float32",
            generate=Mock(return_value=np.array([[1, 2, 3, 4]])),
        )
        fake_torch = types.SimpleNamespace(inference_mode=contextlib.nullcontext)
        fake_transformers = types.SimpleNamespace(
            LogitsProcessorList=list, StoppingCriteria=object, StoppingCriteriaList=list
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(
                "sys.modules", {"torch": fake_torch, "transformers": fake_transformers}
            ),
        ):
            audio = Path(tmp) / "synthetic.wav"
            with wave.open(str(audio), "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(16000)
                handle.writeframes(b"\0" * 320)
            for auto in (False, True, False):
                self.assertEqual(
                    sample.transcribe(audio, automatic_language=auto),
                    "synthetic transcript",
                )
                kwargs = sample.model.generate.call_args.kwargs
                self.assertNotIn("num_beams", kwargs)
                self.assertEqual(sample.language, "Vietnamese")
                self.assertIs(kwargs["do_sample"], False)
                self.assertEqual(kwargs["max_new_tokens"], 256)
                self.assertEqual(
                    sample.processor.decode.call_args.kwargs["return_format"],
                    "transcription_only",
                )
                self.assertEqual(
                    sample.processor.call_args.kwargs["text"],
                    ["prefix" if auto else "prefixlanguage Vietnamese<asr_text>"],
                )
            before = sample.model.generate.call_count
            with self.assertRaises(TimeoutError):
                sample.transcribe(audio, deadline=-1, automatic_language=True)
            with self.assertRaises(ValueError):
                sample.transcribe(audio, automatic_language=1)
            self.assertEqual(sample.model.generate.call_count, before)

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


class BeamSpeech:
    supports_beam_search = True

    def __init__(self):
        self.calls = []

    def transcribe(self, path, **kwargs):
        self.calls.append((path.name, kwargs))
        return path.stem


class CurrentBeamTests(unittest.TestCase):
    def test_only_current_audio_gets_two_beams_and_shared_deadline(self):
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
            backend = BeamSpeech()
            mapping, segments = transcribe_row(
                row, tmp, "train", backend, deadline=99, current_beam_search=True
            )
        self.assertEqual(
            backend.calls,
            [
                ("history.wav", {"deadline": 99}),
                ("current.wav", {"deadline": 99, "num_beams": 2}),
            ],
        )
        self.assertEqual([s["num_beams"] for s in segments], [1, 2])
        self.assertNotIn("DO_NOT_READ_GOLD", str((mapping, segments, backend.calls)))

    def test_greedy_default_does_not_add_backend_arguments_or_trace_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "train/audio"
            folder.mkdir(parents=True)
            (folder / "one.wav").touch()
            backend = BeamSpeech()
            _, segments = transcribe_row(
                {"audio": "audio/one.wav"}, tmp, "train", backend
            )
        self.assertEqual(backend.calls, [("one.wav", {"deadline": None})])
        self.assertNotIn("num_beams", segments[0])

    def test_unsupported_backend_and_non_boolean_flag_are_rejected(self):
        for backend, flag in [(object(), True), (BeamSpeech(), 2)]:
            with self.assertRaises(ValueError):
                transcribe_row({}, ".", "train", backend, current_beam_search=flag)
        with self.assertRaisesRegex(ValueError, "live ASR"):
            run_sample({}, "train", ".", {}, None, None, asr_current_beam_search=True)

    def test_runtime_flag_is_boolean_and_preserved(self):
        self.assertTrue(
            runtime_config({"asr_current_beam_search": True})["asr_current_beam_search"]
        )
        with self.assertRaises(ValueError):
            runtime_config({"asr_current_beam_search": 2})

    def test_live_pipeline_uses_current_beams_and_actual_calls_only(self):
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
            speech = BeamSpeech()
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
                asr_current_beam_search=True,
                controller="native",
            )
        self.assertEqual(pred["tool_calls"], env.get_tool_calls())
        self.assertEqual(len(pred["tool_calls"]), 2)
        self.assertFalse(trace["execution_error"])
        self.assertFalse(trace["timed_out"])
        self.assertEqual(trace["timing_scope"], "audio-history-plus-agent")
        self.assertEqual([s["num_beams"] for s in trace["asr_segments"]], [1, 2])
        self.assertEqual(mapping[row["audio"]], "current")
        self.assertNotIn("FORBIDDEN_", str(backend.messages))

    def test_transformers_dispatch_preserves_forced_language_and_determinism(self):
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
            for beams in (1, 2):
                self.assertEqual(
                    sample.transcribe(audio, num_beams=beams), "synthetic transcript"
                )
                kwargs = sample.model.generate.call_args.kwargs
                self.assertEqual(kwargs.get("num_beams", 1), beams)
                self.assertIs(kwargs["do_sample"], False)
                self.assertEqual(kwargs["max_new_tokens"], 256)
                self.assertEqual(
                    sample.processor.call_args.kwargs["text"],
                    ["prefixlanguage Vietnamese<asr_text>"],
                )
            before = sample.model.generate.call_count
            with self.assertRaises(TimeoutError):
                sample.transcribe(audio, deadline=-1, num_beams=2)
            with self.assertRaises(ValueError):
                sample.transcribe(audio, num_beams=True)
            self.assertEqual(sample.model.generate.call_count, before)

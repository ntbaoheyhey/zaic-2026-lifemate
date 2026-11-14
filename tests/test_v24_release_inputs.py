import contextlib
import io
import json
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from test_v22_release_runtime import TestEnvironment, TestHandler
from v21_release import visible_rows
from v22_asr_train import read_audio
from v22_release_asr import BatchedASR, sample_audio_paths
from v22_release_entrypoint import ReleaseSession, select_rows
from v22_release_runtime import ReleaseWatchdog
from v24_release_audio import read_release_audio

from lifemate.asr import transcribe_row


def write_wav(path, values, *, rate=16000, channels=1, width=2):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setparams((channels, width, rate, 0, "NONE", "not compressed"))
        wav.writeframes(values)


class ReleaseInputTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = self.root / "public_test"
        (self.folder / "audio").mkdir(parents=True)
        self.layout = {
            "input": self.folder / "public_test.jsonl",
            "split": "public_test",
        }

    def select(self, rows):
        self.layout["input"].write_text("".join(json.dumps(row) + "\n" for row in rows))
        return select_rows(self.layout, self.root, {}, None, False)[0]

    def test_missing_current_and_history_and_duplicate_ids_keep_input_order(self):
        rows = [
            {
                "id": "same",
                "audio": "audio/missing.wav",
                "history": [{"role": "user", "audio": "audio/history.wav"}],
            },
            {"id": "same", "audio": "audio/another.wav"},
        ]
        self.assertEqual(self.select(rows), rows)
        with self.assertRaises(ValueError):
            visible_rows(self.layout, self.root)
        asr = BatchedASR.__new__(BatchedASR)
        asr.release_audio = True
        asr.begin_sample(
            sample_audio_paths(rows[0], self.root, "public_test", allow_missing=True)
        )
        with patch.object(asr, "decode", return_value=["", "current"]):
            transcripts, _ = transcribe_row(rows[0], self.root, "public_test", asr)
        self.assertEqual(
            transcripts, {"audio/history.wav": "", "audio/missing.wav": "current"}
        )

    def test_empty_release_is_valid_and_unsafe_or_supervised_input_still_rejected(self):
        self.assertEqual(self.select([]), [])
        outside = self.root / "outside.wav"
        outside.touch()
        (self.folder / "audio/link.wav").symlink_to(outside)
        for row in (
            {"id": "../unsafe", "audio": "audio/missing.wav"},
            {"id": "safe", "audio": "../outside.wav"},
            {"id": "safe", "audio": "audio/link.wav"},
            {"id": "safe", "audio": "audio/missing.wav", "label": {}},
            {
                "id": "safe",
                "audio": "audio/missing.wav",
                "history": [
                    {"role": "user", "audio": "audio/history.wav", "text": "gold"}
                ],
            },
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.select([row])

    def test_default_writer_keeps_duplicate_rows_four_fields_and_empty_run(self):
        for ids in (["same", "same"], []):
            with self.subTest(ids=ids):
                output = self.root / f"out-{len(ids)}.jsonl"
                worker = ReleaseWatchdog(TestHandler, {}, TestEnvironment, startup=10)
                session = ReleaseSession(worker, output, {"cpu_smoke": False}, {})
                session.rows = [{"id": sid} for sid in ids]
                with contextlib.redirect_stdout(io.StringIO()):
                    result = session.predict()
                rows = [json.loads(line) for line in output.read_text().splitlines()]
                traces = [
                    json.loads(line)
                    for line in output.with_suffix(".traces.jsonl")
                    .read_text()
                    .splitlines()
                ]
                self.assertEqual(result["samples"], len(ids))
                self.assertEqual([row["id"] for row in rows], ids)
                for row, trace in zip(rows, traces, strict=True):
                    self.assertEqual(
                        set(row), {"id", "tool_calls", "state_hash", "time"}
                    )
                    self.assertEqual(row["time"], int(trace["elapsed_seconds"] * 1000))
                    self.assertEqual(len(row["tool_calls"]), 1)
                if rows:
                    self.assertEqual(rows[0]["state_hash"], rows[1]["state_hash"])

    def test_native_pcm_is_bit_identical_and_other_valid_pcm_is_normalized(self):
        native = self.folder / "audio/native.wav"
        values = np.array([-32768, -7, 0, 12, 32767], dtype="<i2")
        write_wav(native, values.tobytes())
        np.testing.assert_array_equal(read_release_audio(native), read_audio(native))
        for rate, channels in ((8000, 1), (16000, 2), (48000, 2)):
            path = self.folder / f"audio/{rate}-{channels}.wav"
            values = np.full((rate // 10, channels), 8192, dtype="<i2")
            write_wav(path, values.tobytes(), rate=rate, channels=channels)
            audio = read_release_audio(path)
            self.assertEqual((audio.shape, audio.dtype), ((1600,), np.dtype("float32")))
            np.testing.assert_array_equal(audio, np.full(1600, 0.25, dtype=np.float32))

    def test_missing_empty_unreadable_and_truncated_audio_are_isolated(self):
        paths = [
            self.folder / f"audio/{name}.wav"
            for name in ("missing", "empty", "bad", "truncated")
        ]
        write_wav(paths[1], b"")
        paths[2].write_bytes(b"not a WAV")
        write_wav(paths[3], np.ones(10, dtype="<i2").tobytes())
        paths[3].write_bytes(paths[3].read_bytes()[:-4])
        for path in paths:
            with self.subTest(path=path):
                self.assertIsNone(read_release_audio(path))

    def test_supported_pcm_widths_preserve_signed_amplitude(self):
        encodings = {
            1: bytes([0, 128, 192]),
            3: b"\x00\x00\x80\x00\x00\x00\x00\x00\x40",
            4: np.array([-2147483648, 0, 1073741824], dtype="<i4").tobytes(),
        }
        for width, raw in encodings.items():
            path = self.folder / f"audio/pcm{width}.wav"
            write_wav(path, raw, width=width)
            audio = read_release_audio(path)
            self.assertEqual(audio.dtype, np.dtype("float32"))
            np.testing.assert_array_equal(audio, [-1, 0, 0.5])

    def test_invalid_clips_do_not_discard_or_reorder_the_valid_batch(self):
        good = self.folder / "audio/good.wav"
        write_wav(good, np.ones(16, dtype="<i2").tobytes())
        paths = [str(good), str(self.folder / "audio/missing.wav"), str(good)]
        asr = BatchedASR.__new__(BatchedASR)
        asr.release_audio, asr.kind, asr.device = True, "whisper", "cpu"
        asr.model = types.SimpleNamespace(
            dtype="float32", generate=Mock(return_value=["first", "last"])
        )

        class Inputs(dict):
            def to(self, *args):
                return self

        asr.processor = types.SimpleNamespace(
            feature_extractor=Mock(return_value=Inputs()),
            batch_decode=lambda tokens, **kwargs: tokens,
        )
        modules = {
            "torch": types.SimpleNamespace(inference_mode=contextlib.nullcontext),
            "transformers": types.SimpleNamespace(
                LogitsProcessorList=list,
                StoppingCriteria=object,
                StoppingCriteriaList=list,
            ),
        }
        with patch.dict("sys.modules", modules):
            self.assertEqual(asr._decode_batch(paths, None, ""), ["first", "", "last"])
            self.assertEqual(asr._decode_batch(paths[1:2], None, ""), [""])
        self.assertEqual(len(asr.processor.feature_extractor.call_args.args[0]), 2)
        asr.model.generate.assert_called_once()


if __name__ == "__main__":
    unittest.main()

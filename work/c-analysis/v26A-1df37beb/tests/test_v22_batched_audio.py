import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from v22_asr_task_eval import PairedASRSample
from v22_release_asr import BatchedASR

from lifemate.asr import transcribe_row


class BatchedAudioTests(unittest.TestCase):
    def test_history_and_current_clips_decode_once_then_reset_per_sample(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("current.wav", "history.wav"):
                path = root / "train/audio" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            row = {
                "id": "sample",
                "audio": "audio/current.wav",
                "history": [{"role": "user", "audio": "audio/history.wav"}],
            }
            asr = object.__new__(BatchedASR)
            asr.decode = Mock(
                side_effect=lambda paths, *args: [Path(p).stem for p in paths]
            )
            sample = object.__new__(PairedASRSample)
            sample.root, sample.split, sample.asr = root, "train", asr

            def execute(instance, current, publish):
                return transcribe_row(current, root, "train", asr)

            with patch("v20_g1_evaluate.G1AudioSample.__call__", execute):
                first = sample(row, lambda *args: None)
                second = sample(row, lambda *args: None)
            self.assertEqual(
                first[0],
                {"audio/history.wav": "history", "audio/current.wav": "current"},
            )
            self.assertEqual(second[0], first[0])
            self.assertEqual(asr.decode.call_count, 2)
            for call in asr.decode.call_args_list:
                self.assertEqual(len(call.args[0]), 2)
            with self.assertRaisesRegex(ValueError, "outside this sample"):
                asr.transcribe(root / "unrelated.wav")

    def test_cached_transcript_still_obeys_sample_deadline(self):
        asr = object.__new__(BatchedASR)
        asr.begin_sample(["current.wav"])
        asr.decode = Mock(return_value=["transcript"])
        self.assertEqual(asr.transcribe("current.wav"), "transcript")
        with self.assertRaises(TimeoutError):
            asr.transcribe("current.wav", deadline=time.monotonic() - 1)
        self.assertEqual(asr.decode.call_count, 1)

    def test_missing_or_empty_batch_outputs_never_use_text_fallback(self):
        for outputs in ([], [""], ["valid", "extra"]):
            with self.subTest(outputs=outputs):
                asr = object.__new__(BatchedASR)
                asr.begin_sample(["current.wav"])
                asr.decode = Mock(return_value=outputs)
                with self.assertRaises(ValueError):
                    asr.transcribe("current.wav")


if __name__ == "__main__":
    unittest.main()

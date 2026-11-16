import unittest
import wave
from pathlib import Path
from unittest.mock import Mock

from cuda_warmup import synthetic_warmup


class SyntheticWarmupTests(unittest.TestCase):
    def test_only_synthetic_tokens_and_silence_before_real_samples(self):
        backend, asr = Mock(), Mock()
        seen = []

        def transcribe(path, *, deadline):
            seen.append(Path(path))
            with wave.open(str(path), "rb") as audio:
                self.assertEqual(audio.getframerate(), 16000)
                self.assertEqual(audio.getnchannels(), 1)
                self.assertEqual(audio.readframes(16000), b"\0\0" * 16000)
            self.assertGreater(deadline, 0)

        asr.transcribe.side_effect = transcribe
        self.assertGreaterEqual(synthetic_warmup(backend, asr), 0)
        self.assertEqual(backend.complete.call_count, 3)
        for call in backend.complete.call_args_list:
            self.assertEqual(set(call.args[0][0]), {"role", "content"})
            self.assertEqual(set(call.args[0][0]["content"].split()), {"0"})
            self.assertEqual(call.kwargs["max_tokens"], 2)
        backend.start_sample.assert_called_once()
        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0].exists())

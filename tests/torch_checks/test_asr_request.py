import sys
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from lifemate.asr import TransformersASR


class ASRRequestTests(unittest.TestCase):
    def test_native_processor_uses_original_forced_language_prompt(self):
        class Inputs(dict):
            def to(self, device, dtype):
                return self

        sample = TransformersASR.__new__(TransformersASR)
        sample.language, sample.max_tokens = "Vietnamese", 256
        sample.processor = Mock()
        sample.processor.apply_chat_template.return_value = "synthetic-rendered-prefix"
        sample.processor.return_value = Inputs(input_ids=torch.tensor([[1, 2, 3]]))
        sample.processor.decode.return_value = "Nội dung tổng hợp."
        sample.model = SimpleNamespace(
            device=torch.device("cpu"),
            dtype=torch.float32,
            generate=Mock(return_value=torch.tensor([[1, 2, 3, 4]])),
        )
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "synthetic.wav"
            with wave.open(str(audio), "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(16000)
                handle.writeframes(b"\0" * 32000)
            self.assertEqual(sample.transcribe(audio), "Nội dung tổng hợp.")
        sample.processor.apply_chat_template.assert_called_once_with(
            [
                {"role": "system", "content": ""},
                {"role": "user", "content": [{"type": "audio", "audio": ""}]},
            ],
            add_generation_prompt=True,
            tokenize=False,
        )
        sample.processor.apply_transcription_request.assert_not_called()
        kwargs = sample.processor.call_args.kwargs
        self.assertEqual(kwargs["audio"][0].shape, (16000,))
        self.assertEqual(
            kwargs["text"], ["synthetic-rendered-prefixlanguage Vietnamese<asr_text>"]
        )
        self.assertEqual(kwargs["return_tensors"], "pt")
        self.assertEqual(kwargs["audio_kwargs"], {"sampling_rate": 16000})
        self.assertFalse(sample.model.generate.call_args.kwargs["do_sample"])
        self.assertEqual(sample.model.generate.call_args.kwargs["max_new_tokens"], 256)


if __name__ == "__main__":
    unittest.main()

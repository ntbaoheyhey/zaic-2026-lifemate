import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from transcribe_training import model_fingerprints, transcribe_resumable


class TrainingASRTests(unittest.TestCase):
    def test_model_weights_and_tokenizer_changes_invalidate_resume(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "model"
            model.mkdir()
            weights = model / "model.safetensors"
            tokenizer = model / "tokenizer.json"
            with self.assertRaisesRegex(ValueError, "weights"):
                model_fingerprints(model)
            weights.write_bytes(b"synthetic weights")
            tokenizer.write_text("{}")
            original = model_fingerprints(model)
            backend = Mock()
            backend.transcribe.side_effect = ["first", "second"]
            output = Path(folder) / "output"
            self.run_asr(output, backend, provenance={"model_sha256": original})
            for path in (weights, tokenizer):
                before = path.read_bytes()
                path.write_bytes(before + b"changed")
                changed = model_fingerprints(model)
                self.assertNotEqual(changed, original)
                with self.assertRaisesRegex(ValueError, "provenance"):
                    self.run_asr(output, None, provenance={"model_sha256": changed})
                path.write_bytes(before)

    def run_asr(self, directory, backend, *, resume=True, provenance=None):
        return transcribe_resumable(
            directory,
            provenance or {"model": "synthetic", "source": "fixed"},
            ["audio/one.wav", "audio/two.wav"],
            lambda path: path,
            lambda: backend,
            resume,
        )

    def test_interruption_resumes_only_missing_audio_without_gold_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            backend = Mock()
            backend.transcribe.side_effect = ["first", RuntimeError("interrupted")]
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                self.run_asr(folder, backend)
            checkpoint = json.loads((Path(folder) / "checkpoint.json").read_text())
            self.assertEqual(len(checkpoint["records"]), 1)
            backend = Mock()
            backend.transcribe.return_value = "second"
            result = self.run_asr(folder, backend)
            backend.transcribe.assert_called_once_with("audio/two.wav")
            self.assertEqual(result["audio_files"], 2)
            self.assertEqual(
                json.loads((Path(folder) / "transcripts.json").read_text()),
                {"audio/one.wav": "first", "audio/two.wav": "second"},
            )

    def test_complete_resume_repairs_derived_mapping_without_loading_model(self):
        with tempfile.TemporaryDirectory() as folder:
            backend = Mock()
            backend.transcribe.side_effect = ["first", "second"]
            self.run_asr(folder, backend)
            (Path(folder) / "transcripts.json").unlink()
            with patch(
                "transcribe_training.time.monotonic", side_effect=AssertionError
            ):
                result = self.run_asr(folder, None)
            self.assertEqual(result["status"], "complete")
            self.assertEqual(
                len(json.loads((Path(folder) / "transcripts.json").read_text())), 2
            )

    def test_changed_provenance_or_non_resume_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            backend = Mock()
            backend.transcribe.side_effect = ["first", "second"]
            self.run_asr(folder, backend)
            before = (Path(folder) / "checkpoint.json").read_bytes()
            with self.assertRaisesRegex(ValueError, "provenance"):
                self.run_asr(folder, None, provenance={"model": "different"})
            with self.assertRaisesRegex(ValueError, "resume"):
                self.run_asr(folder, None, resume=False)
            self.assertEqual((Path(folder) / "checkpoint.json").read_bytes(), before)

    def test_orphan_duplicate_and_empty_result_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "transcripts.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Orphan"):
                self.run_asr(folder, None)
        with tempfile.TemporaryDirectory() as folder:
            backend = Mock()
            backend.transcribe.return_value = " "
            with self.assertRaisesRegex(ValueError, "Empty"):
                self.run_asr(folder, backend)
            self.assertEqual(
                json.loads((Path(folder) / "checkpoint.json").read_text())["records"],
                [],
            )
            backend.transcribe.return_value = "valid"
            self.run_asr(folder, backend)
            path = Path(folder) / "checkpoint.json"
            state = json.loads(path.read_text())
            state["records"][1]["audio"] = state["records"][0]["audio"]
            path.write_text(json.dumps(state))
            with self.assertRaisesRegex(ValueError, "out-of-order"):
                self.run_asr(folder, None)

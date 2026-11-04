import hashlib
import json
import tempfile
import types
import unittest
import wave
from pathlib import Path

from asr_comparison_common import (
    audit_gipformer_labels,
    enforce_parameter_budget,
    gipformer_has_ctc,
    gipformer_training_text,
    normalize,
    score_transcripts,
    verified_split,
    whisper_parameters,
)


class ASRComparisonTests(unittest.TestCase):
    def test_gipformer_label_casing_preserves_vietnamese_and_numbers(self):
        self.assertEqual(
            gipformer_training_text("Mở nhạc lúc 7:30+"), "MỞ NHẠC LÚC 7 30+"
        )

    def label_tokenizer(self):
        def encode(text):
            pieces = [
                types.SimpleNamespace(id=2 if word in {"7", "Ω"} else 3, surface=word)
                for word in text.split()
            ]
            return types.SimpleNamespace(pieces=pieces)

        return types.SimpleNamespace(unk_id=lambda: 2, encode_as_immutable_proto=encode)

    def test_gipformer_label_audit_reports_representable_text_and_numeric_oov(self):
        result = audit_gipformer_labels(
            [{"text": "mở nhạc 7"}], self.label_tokenizer(), 0.4
        )
        self.assertEqual(result["case"], "uppercase")
        self.assertEqual(result["unknown_tokens"], 1)
        self.assertEqual(result["samples"], 1)

    def test_gipformer_label_audit_rejects_unknown_letters(self):
        with self.assertRaisesRegex(ValueError, "unknown letters"):
            audit_gipformer_labels([{"text": "mở Ω"}], self.label_tokenizer(), 1.0)

    def test_gipformer_label_audit_rejects_too_many_unknown_tokens(self):
        with self.assertRaisesRegex(ValueError, "unknown-token limit"):
            audit_gipformer_labels(
                [{"text": "mở nhạc 7"}], self.label_tokenizer(), 0.01
            )

    def test_gipformer_pretrained_ctc_head_is_detected_and_not_silently_dropped(self):
        self.assertFalse(gipformer_has_ctc({"encoder.weight": 1}))
        self.assertTrue(
            gipformer_has_ctc({"ctc_output.1.weight": 1, "ctc_output.1.bias": 2})
        )
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            gipformer_has_ctc({"ctc_output.1.weight": 1})

    def test_exact_budget_boundary_is_rejected(self):
        config = {
            "llm_parameters_conservative": 4_659_865_088,
            "total_parameter_limit_exclusive": 6_000_000_000,
        }
        self.assertEqual(enforce_parameter_budget(808_878_080, config), 5_468_743_168)
        with self.assertRaises(ValueError):
            enforce_parameter_budget(1_340_134_912, config)

    def test_whisper_counts_match_published_turbo_tensor_metadata(self):
        config = {
            "d_model": 1280,
            "encoder_ffn_dim": 5120,
            "decoder_ffn_dim": 5120,
            "num_mel_bins": 128,
            "max_source_positions": 1500,
            "encoder_layers": 32,
            "decoder_layers": 4,
            "vocab_size": 51866,
            "max_target_positions": 448,
        }
        self.assertEqual(whisper_parameters(config), 808_878_080)
        config.update(
            d_model=1024,
            encoder_ffn_dim=4096,
            decoder_ffn_dim=4096,
            num_mel_bins=80,
            encoder_layers=24,
            decoder_layers=24,
            vocab_size=51865,
        )
        self.assertEqual(whisper_parameters(config), 763_857_920)

    def test_vietnamese_normalization_keeps_accents_and_numbers(self):
        self.assertEqual(normalize("MỞ, nhạc 123!"), "mở nhạc 123")
        self.assertEqual(score_transcripts([("Mở nhạc!", "mở nhạc")])["wer"], 0)

    def test_corpus_error_rate_is_weighted_by_reference_tokens(self):
        metrics = score_transcripts([("a b c", "a b c"), ("d", "")])
        self.assertEqual(metrics["wer"], 0.25)
        with self.assertRaises(ValueError):
            score_transcripts([])

    def bundle(self, root):
        (root / "audio").mkdir()
        for name, sample in [("a", 100), ("b", 200)]:
            with wave.open(str(root / "audio" / (name + ".wav")), "wb") as audio:
                audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                audio.writeframes(sample.to_bytes(2, "little") * 160)
        for split, name in [("train", "a"), ("train-heldout", "b")]:
            (root / (split + ".jsonl")).write_text(
                json.dumps({"audio": "audio/" + name + ".wav", "text": "mở nhạc"})
                + "\n"
            )
        (root / "source-partitions.json").write_text(
            json.dumps({"train": ["a"], "train-heldout": ["b"]})
        )
        return self.freeze(root)

    def freeze(self, root):
        manifest = {
            "kind": "original-train-only-asr-v5",
            "counts": {"train": {"audio": 1}, "train-heldout": {"audio": 1}},
            "files_sha256": {
                str(path.relative_to(root)).replace("\\", "/"): hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
                for path in root.rglob("*")
                if path.is_file() and path.name != "manifest.json"
            },
        }
        (root / "manifest.json").write_text(json.dumps(manifest))
        return {
            "data_manifest_sha256": hashlib.sha256(
                (root / "manifest.json").read_bytes()
            ).hexdigest(),
            "train_audio": 1,
            "heldout_audio": 1,
            "max_audio_seconds": 30,
        }

    def test_frozen_bundle_accepts_disjoint_audio_and_rejects_changed_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = self.bundle(root)
            self.assertEqual(len(verified_split(root, config)["train"]), 1)
            (root / "audio/a.wav").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Changed or unsafe"):
                verified_split(root, config)

    def test_source_overlap_is_rejected_even_with_matching_file_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.bundle(root)
            (root / "source-partitions.json").write_text(
                json.dumps({"train": ["a"], "train-heldout": ["a"]})
            )
            config = self.freeze(root)
            with self.assertRaisesRegex(ValueError, "sources overlap"):
                verified_split(root, config)

    def test_duplicate_audio_across_splits_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.bundle(root)
            (root / "audio/b.wav").write_bytes((root / "audio/a.wav").read_bytes())
            config = self.freeze(root)
            with self.assertRaisesRegex(ValueError, "Audio bytes overlap"):
                verified_split(root, config)


if __name__ == "__main__":
    unittest.main()

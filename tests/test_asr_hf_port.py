import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from download_cuda_models import model_spec
from prepare_asr_hf import convert, native_config, native_name


class ASRHFPortTests(unittest.TestCase):
    def fixture(self, root, *, unequal_head=False):
        source = root / "source"
        source.mkdir()
        tensors = {
            "thinker.model.embed_tokens.weight": ([2, 3], b"\x01\x02" * 6),
            "thinker.lm_head.weight": (
                [2, 3],
                (b"\x03\x04" if unequal_head else b"\x01\x02") * 6,
            ),
            "thinker.audio_tower.proj1.weight": ([2, 2], b"\x05\x06" * 4),
            "thinker.audio_tower.proj2.weight": ([3, 2], b"\x07\x08" * 6),
        }
        header, payload = {}, b""
        for name, (shape, data) in tensors.items():
            header[name] = {
                "dtype": "BF16",
                "shape": shape,
                "data_offsets": [len(payload), len(payload) + len(data)],
            }
            payload += data
        raw = json.dumps(header).encode()
        (source / "model.safetensors").write_bytes(
            struct.pack("<Q", len(raw)) + raw + payload
        )
        (source / "config.json").write_text(
            json.dumps(
                {
                    "model_type": "qwen3_asr",
                    "thinker_config": {
                        "audio_config": {
                            "model_type": "original",
                            "max_source_positions": 1500,
                            "n_window": 50,
                            "d_model": 2,
                            "output_dim": 3,
                        },
                        "text_config": {
                            "model_type": "qwen3",
                            "hidden_size": 3,
                            "tie_word_embeddings": True,
                        },
                        "audio_token_id": 10,
                    },
                }
            )
        )
        (source / "preprocessor_config.json").write_text(
            json.dumps(
                {
                    "feature_extractor_type": "WhisperFeatureExtractor",
                    "feature_size": 128,
                }
            )
        )
        (source / "tokenizer_config.json").write_text(
            '{"tokenizer_class":"Qwen2Tokenizer"}'
        )
        (source / "download-manifest.json").write_text(
            json.dumps({"repo_id": "allowed/source", "revision": "fixed"})
        )
        entry = {
            "base_model": "allowed/source",
            "base_revision": "fixed",
            "base_parameter_count": 22,
        }
        return source, entry, payload

    def test_conversion_preserves_all_weight_bytes_and_config_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, entry, payload = self.fixture(root)
            before = {p.name: p.read_bytes() for p in source.iterdir()}
            output = root / "ported"
            manifest = convert(source, output, entry)
            raw = (output / "model.safetensors").read_bytes()
            n = struct.unpack("<Q", raw[:8])[0]
            self.assertEqual(raw[8 + n :], payload)
            self.assertEqual(
                set(json.loads(raw[8 : 8 + n])),
                {
                    "model.language_model.embed_tokens.weight",
                    "lm_head.weight",
                    "model.multi_modal_projector.linear_1.weight",
                    "model.multi_modal_projector.linear_2.weight",
                },
            )
            cfg = json.loads((output / "config.json").read_text())
            self.assertEqual(cfg["text_config"]["hidden_size"], 3)
            self.assertEqual(cfg["audio_config"]["max_position_embeddings"], 1500)
            self.assertEqual(cfg["audio_config"]["model_type"], "qwen3_asr_encoder")
            self.assertEqual(
                json.loads((output / "preprocessor_config.json").read_text())[
                    "feature_extractor_type"
                ],
                "Qwen3ASRFeatureExtractor",
            )
            self.assertEqual(manifest["tensor_elements_conservative"], 22)
            self.assertFalse(manifest["cuda_verified"])
            self.assertEqual({p.name: p.read_bytes() for p in source.iterdir()}, before)
            with self.assertRaisesRegex(ValueError, "fresh output"):
                convert(source, output, entry)

    def test_rejects_wrong_source_pin_count_or_unequal_tied_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, entry, _ = self.fixture(root, unequal_head=True)
            for change in ({"base_revision": "other"}, {"base_parameter_count": 23}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    convert(source, root / "rejected", {**entry, **change})
                self.assertFalse((root / "rejected").exists())
            with self.assertRaisesRegex(
                ValueError, "Tied embedding/head values differ"
            ):
                convert(source, root / "unequal", entry)

    def test_packaged_hashes_do_not_depend_on_download_file_creation_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, entry, _ = self.fixture(root)
            first, second = root / "first", root / "second"
            convert(source, first, entry)
            original = Path.iterdir

            def reversed_inventory(path):
                return iter(sorted(original(path), reverse=True))

            with patch.object(Path, "iterdir", reversed_inventory):
                convert(source, second, entry)
            self.assertEqual(
                {p.name: p.read_bytes() for p in first.iterdir()},
                {p.name: p.read_bytes() for p in second.iterdir()},
            )

    def test_unknown_layout_or_tensor_names_fail_closed(self):
        with self.assertRaises(ValueError):
            native_name("unrecognized.weight")
        with self.assertRaises(ValueError):
            native_config({"model_type": "qwen3_asr", "text_config": {}})

    def test_preserves_source_version_and_translates_only_audited_default_rope(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, _, _ = self.fixture(Path(tmp))
            cfg = json.loads((source / "config.json").read_text())
            cfg["transformers_version"] = "4.57.6"
            text = cfg["thinker_config"]["text_config"]
            text["rope_theta"] = 1_000_000
            text["rope_scaling"] = {
                "rope_type": "default",
                "type": "default",
                "mrope_section": [24, 20, 20],
                "mrope_interleaved": True,
                "interleaved": True,
            }
            converted = native_config(cfg)
            self.assertEqual(converted["transformers_version"], "4.57.6")
            self.assertEqual(
                converted["text_config"]["rope_scaling"], {"rope_type": "default"}
            )
            self.assertEqual(converted["text_config"]["rope_theta"], 1_000_000)
            self.assertIn("mrope_section", text["rope_scaling"])
            text["rope_scaling"]["rope_type"] = "dynamic"
            with self.assertRaises(ValueError):
                native_config(cfg)

    def test_downloader_uses_only_pinned_original_allowlist_repository(self):
        entry = {
            "base_model": "allowed/original",
            "base_revision": "a" * 40,
            "base_parameter_count": 123,
            "license": "Apache-2.0",
        }
        self.assertEqual(
            model_spec("qwen3-asr", {"qwen3-asr": entry}),
            ("allowed/original", "a" * 40, 123, "Apache-2.0"),
        )
        for revision in (None, "main", "x" * 40):
            bad = {**entry, "base_revision": revision or ""}
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                model_spec("qwen3-asr", {"qwen3-asr": bad})


if __name__ == "__main__":
    unittest.main()

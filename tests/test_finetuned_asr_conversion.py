import json
import struct
import tempfile
import unittest
from pathlib import Path

from convert_finetuned_asr_mlx import original_name, restore_names, verify_merged
from count_model_tensors import read_headers
from prepare_asr_hf import digest, native_name


def weights(path, names):
    header = {}
    cursor = 0
    for name in names:
        header[name] = {
            "dtype": "F16",
            "shape": [2, 3],
            "data_offsets": [cursor, cursor + 12],
        }
        cursor += 12
    raw = json.dumps(header).encode()
    path.write_bytes(struct.pack("<Q", len(raw)) + raw + bytes(range(cursor)))


class FinetunedASRConversionTests(unittest.TestCase):
    def fixture(self, root):
        original, source = root / "original", root / "merged"
        original.mkdir()
        source.mkdir()
        names = [
            "thinker.model.embed_tokens.weight",
            "thinker.audio_tower.proj1.weight",
        ]
        weights(original / "model.safetensors", [*names, "thinker.lm_head.weight"])
        weights(source / "model.safetensors", [native_name(n) for n in names])
        allowed = {
            "base_model": "synthetic/base",
            "base_revision": "pin",
            "base_parameter_count": 18,
        }
        (original / "download-manifest.json").write_text(
            json.dumps(
                {
                    "repo_id": allowed["base_model"],
                    "revision": "pin",
                    "base_parameter_count": 18,
                }
            )
        )
        (original / "config.json").write_text(
            json.dumps(
                {"thinker_config": {"text_config": {"tie_word_embeddings": True}}}
            )
        )
        record = {
            "status": "export-complete",
            "training_completed": True,
            "base_model": allowed["base_model"],
            "base_revision": "pin",
            "merged_layers_verified": 2,
            "base_parameters": 12,
            "source_tensor_sha256": digest(original / "model.safetensors"),
            "files_sha256": {"model.safetensors": digest(source / "model.safetensors")},
        }
        (source / "run.json").write_text(json.dumps(record))
        return original, source, allowed

    def test_complete_pinned_export_verifies_inventory_and_payload(self):
        with tempfile.TemporaryDirectory() as folder:
            original, source, allowed = self.fixture(Path(folder))
            self.assertEqual(verify_merged(source, original, allowed)[2], 12)
            target = Path(folder) / "restored.safetensors"
            payload = restore_names(source / "model.safetensors", target)
            self.assertEqual(len(payload), 64)
            restored = Path(folder) / "restored"
            restored.mkdir()
            target.rename(restored / target.name)
            self.assertEqual(
                set(read_headers(restored)[0]),
                {
                    "thinker.model.embed_tokens.weight",
                    "thinker.audio_tower.proj1.weight",
                },
            )
            with self.assertRaises(ValueError):
                original_name("unrecognized.weight")

    def test_rejects_changed_merged_file_or_base_payload(self):
        with tempfile.TemporaryDirectory() as folder:
            original, source, allowed = self.fixture(Path(folder))
            weight = source / "model.safetensors"
            before = weight.read_bytes()
            weight.write_bytes(before[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "export hashes"):
                verify_merged(source, original, allowed)
            weight.write_bytes(before)
            base = original / "model.safetensors"
            base.write_bytes(base.read_bytes()[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "base tensor hash"):
                verify_merged(source, original, allowed)

    def test_rejects_wrong_revision_and_incomplete_export(self):
        with tempfile.TemporaryDirectory() as folder:
            original, source, allowed = self.fixture(Path(folder))
            path = source / "run.json"
            saved = json.loads(path.read_text())
            for patch in (
                {"base_revision": "other"},
                {"training_completed": False},
                {"merged_layers_verified": 0},
                {"base_parameters": 13},
            ):
                path.write_text(json.dumps({**saved, **patch}))
                with self.subTest(patch=patch), self.assertRaises(ValueError):
                    verify_merged(source, original, allowed)

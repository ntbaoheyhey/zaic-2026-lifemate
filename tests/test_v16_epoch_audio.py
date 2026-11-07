"""Check epoch-export admission through the real offline audio verifier."""

import copy
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_audio import verify_checkpoint
from cuda_latency import digest


class EpochAudioTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        # Exercise the multi-shard format produced by save_pretrained, with
        # actual safetensors headers/bytes and no heavyweight model dependency.
        for i in range(2):
            header = json.dumps(
                {f"weight{i}": {"dtype": "F16", "shape": [2], "data_offsets": [0, 4]}}
            ).encode()
            (self.root / f"model-{i:05d}-of-00002.safetensors").write_bytes(
                struct.pack("<Q", len(header)) + header + b"\x00" * 4
            )
        (self.root / "config.json").write_text("{}")
        self.expected = {
            "repo_id": "synthetic/model",
            "revision": "pinned",
            "base_parameter_count": 6,
        }
        self.record = {
            "status": "export-complete",
            "train_id": "B1",
            "epoch": 1,
            "retrieval": "mmr_quota",
            "quality_measured": False,
            "base_model": "synthetic/model",
            "base_revision": "pinned",
            "bundle_sha256": "a" * 64,
            "epoch_checkpoint_sha256": "b" * 64,
            "saved_tensor_elements": 4,
            "combined_with_declared_asr": 8,
            "merged_layers_verified": 248,
            "merged_layer_sha256": {f"layer{i}": "c" * 64 for i in range(248)},
            "files_sha256": {p.name: digest(p) for p in self.root.iterdir()},
        }

    def save(self, record):
        (self.root / "run.json").write_text(json.dumps(record))
        (self.root / "download-manifest.json").write_text(
            json.dumps(
                {
                    **self.expected,
                    "conversion": record,
                }
            )
        )

    def test_epoch_and_retrieval_variants_preserve_original_provenance(self):
        for epoch in (1, 2):
            for retrieval in ("mmr_quota", "none"):
                record = {**self.record, "epoch": epoch, "retrieval": retrieval}
                self.save(record)
                before = (self.root / "run.json").read_bytes()
                result = verify_checkpoint(self.root, self.expected)
                self.assertEqual(result["manifest"]["conversion"], record)
                self.assertEqual(result["tensor_elements_conservative"], 4)
                self.assertEqual((self.root / "run.json").read_bytes(), before)
                self.assertNotIn("best_loss", result["manifest"]["conversion"])

    def test_rejects_incomplete_or_wrong_epoch_provenance(self):
        cases = [
            {"epoch": 0},
            {"epoch": 3},
            {"epoch": True},
            {"train_id": ""},
            {"retrieval": "other"},
            {"bundle_sha256": "not-a-hash"},
            {"epoch_checkpoint_sha256": None},
            {"merged_layers_verified": 247},
            {"merged_layer_sha256": {}},
            {"merged_layer_sha256": []},
            {"saved_tensor_elements": 5},
            {"saved_tensor_elements": True},
            {"combined_with_declared_asr": 6_000_000_000},
            {"combined_with_declared_asr": 4},
            {"base_revision": "wrong"},
        ]
        for change in cases:
            with self.subTest(change=change):
                self.save({**self.record, **change})
                with self.assertRaises(ValueError):
                    verify_checkpoint(self.root, self.expected)
        self.save(self.record)
        with self.assertRaises(ValueError):
            verify_checkpoint(self.root, self.expected, converted=True)

    def test_rejects_changed_weight_bytes_and_download_record(self):
        self.save(self.record)
        manifest = self.root / "download-manifest.json"
        manifest.unlink()
        with self.assertRaisesRegex(ValueError, "original download"):
            verify_checkpoint(self.root, self.expected)
        self.save(self.record)
        pin = json.loads(manifest.read_text())
        pin["conversion"]["epoch"] = 2
        manifest.write_text(json.dumps(pin))
        with self.assertRaisesRegex(ValueError, "records differ"):
            verify_checkpoint(self.root, self.expected)
        self.save(self.record)
        path = next(self.root.glob("*.safetensors"))
        path.write_bytes(path.read_bytes()[:-1] + b"\x01")
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            verify_checkpoint(self.root, self.expected)

    def test_epoch_fields_do_not_bypass_fp16_tensor_validation(self):
        path = next(self.root.glob("*.safetensors"))
        path.write_bytes(path.read_bytes().replace(b'"F16"', b'"I16"'))
        record = copy.deepcopy(self.record)
        record["files_sha256"][path.name] = digest(path)
        self.save(record)
        with self.assertRaisesRegex(ValueError, "FP16 tensor count"):
            verify_checkpoint(self.root, self.expected)


if __name__ == "__main__":
    unittest.main()

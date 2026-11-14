"""Protect evidence indexing and stage ordering against misleading handoffs."""

import json
import tempfile
import unittest
from pathlib import Path

from dossier_manifest import digest, index_dossier, source_pins, stage_order


class EvidenceIntegrityTests(unittest.TestCase):
    def test_reindex_has_no_hash_cycle_or_stale_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = root / "receipt.json"
            receipt.write_text('{"epochs": 4}\n')
            first = index_dossier(root)
            second = index_dossier(root)
            self.assertEqual(first["files_sha256"], second["files_sha256"])
            self.assertNotIn("manifest.json", second["files_sha256"])
            content = json.loads((root / "FILES.json").read_text())
            self.assertEqual(content, {"receipt.json": digest(receipt)})
            receipt.write_text('{"epochs": 6}\n')
            third = index_dossier(root)
            self.assertNotEqual(second["files_sha256"], third["files_sha256"])
            for name, value in third["files_sha256"].items():
                self.assertEqual(value, digest(root / name))

    def test_model_bytes_and_symlinks_are_not_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            weight = root / "model.safetensors"
            weight.write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                source_pins(root)
            weight.unlink()
            target = root / "config.json"
            target.write_text("{}")
            (root / "alias.json").symlink_to(target)
            with self.assertRaises(ValueError):
                source_pins(root)
            with self.assertRaises(ValueError):
                index_dossier(root)

    def test_dependency_after_consumer_and_duplicate_are_rejected(self):
        parent = {"id": "stage-a", "depends_on": []}
        child = {"id": "stage-b", "depends_on": ["stage-a"]}
        self.assertEqual(set(stage_order([parent, child])), {"stage-a", "stage-b"})
        with self.assertRaises(ValueError):
            stage_order([child, parent])
        with self.assertRaises(ValueError):
            stage_order([parent, parent])


if __name__ == "__main__":
    unittest.main()

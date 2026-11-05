"""Exact payload gates are CPU metadata work, with no torch import required."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v13_sdpa_diagnostic import CONFIG, file_hash, verify_payload


class PayloadTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "config.json").write_text(json.dumps({"component": CONFIG}))
        (self.root / "source.py").write_text("# artificial source\n")
        self.freeze()

    def freeze(self):
        (self.root / "manifest.json").write_text(
            json.dumps(
                {
                    "files_sha256": {
                        p.name: file_hash(p)
                        for p in self.root.iterdir()
                        if p.is_file() and p.name != "manifest.json"
                    }
                }
            )
        )
        self.pin = file_hash(self.root / "manifest.json")

    def test_exact_payload_and_reject_unapproved_manifest(self):
        self.assertEqual(verify_payload(self.root, self.pin)["component"], CONFIG)
        with self.assertRaisesRegex(ValueError, "approval required"):
            verify_payload(self.root, "0" * 64)

    def test_missing_extra_source_and_nested_manifest_refuse(self):
        for relative in ("extra.py", "nested/manifest.json"):
            path = self.root / relative
            path.parent.mkdir(exist_ok=True)
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "inventory"):
                verify_payload(self.root, self.pin)
            path.unlink()
        (self.root / "source.py").unlink()
        with self.assertRaisesRegex(ValueError, "inventory"):
            verify_payload(self.root, self.pin)

    def test_source_hash_and_fixture_changes_refuse(self):
        (self.root / "source.py").write_text("# drift\n")
        with self.assertRaisesRegex(ValueError, "source pin"):
            verify_payload(self.root, self.pin)
        (self.root / "config.json").write_text(
            json.dumps({"component": dict(CONFIG, sequence=12000)})
        )
        self.freeze()
        with self.assertRaisesRegex(ValueError, "fixture differs"):
            verify_payload(self.root, self.pin)

    def test_symlink_even_with_matching_content_refuses(self):
        (self.root / "source.py").unlink()
        (self.root / "source.py").symlink_to("config.json")
        self.freeze()
        with self.assertRaisesRegex(ValueError, "source pin"):
            verify_payload(self.root, self.pin)


if __name__ == "__main__":
    unittest.main()

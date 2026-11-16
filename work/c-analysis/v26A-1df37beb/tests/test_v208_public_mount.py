import hashlib
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from v208_public_worker import sha, stage_public_input


class PublicMountTests(unittest.TestCase):
    def fixture(self, root):
        source = root / "input" / "expanded"
        source.mkdir(parents=True)
        path = source / "data" / "sample.json"
        path.parent.mkdir()
        path.write_bytes(b'{"visible":true}\n')
        manifest = source / "manifest.json"
        manifest.write_text(
            json.dumps({"files_sha256": {"data/sample.json": sha(path)}})
        )
        return source, {
            "input_archive_sha256": "a" * 64,
            "input_manifest_sha256": sha(manifest),
        }

    def test_archive_and_expanded_upload_produce_identical_pinned_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, plan = self.fixture(root)
            stage_public_input(root / "input", root / "expanded-result", plan)
            archive_dir = root / "archived"
            archive_dir.mkdir()
            archive = archive_dir / "public-input.tar.gz"
            with tarfile.open(archive, "w:gz") as stream:
                for path in sorted(source.rglob("*")):
                    if path.is_file():
                        stream.add(path, arcname=str(path.relative_to(source)))
            stage_public_input(
                archive_dir,
                root / "archive-result",
                plan | {"input_archive_sha256": sha(archive)},
            )
            for name in ("manifest.json", "data/sample.json"):
                self.assertEqual(
                    (root / "expanded-result" / name).read_bytes(),
                    (root / "archive-result" / name).read_bytes(),
                )

    def test_modified_missing_or_unbound_expanded_data_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, plan = self.fixture(root)
            with self.assertRaises(ValueError):
                stage_public_input(
                    root / "input", root / "result", {"input_archive_sha256": "a" * 64}
                )
            path = source / "data/sample.json"
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                stage_public_input(root / "input", root / "result", plan)
            self.assertFalse((root / "result").exists())
            path.unlink()
            with self.assertRaises(ValueError):
                stage_public_input(root / "input", root / "result", plan)

    def test_rehashed_escaping_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, plan = self.fixture(root)
            outside = root / "input" / "outside"
            outside.write_bytes(b"outside")
            manifest = source / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "files_sha256": {
                            "../outside": hashlib.sha256(b"outside").hexdigest()
                        }
                    }
                )
            )
            with self.assertRaises(ValueError):
                stage_public_input(
                    root / "input",
                    root / "result",
                    plan | {"input_manifest_sha256": sha(manifest)},
                )

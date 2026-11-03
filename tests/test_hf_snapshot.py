import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location(
    "verify_hf_snapshot", Path("scripts/verify_hf_snapshot.py")
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SnapshotTests(unittest.TestCase):
    def fixture(self, root):
        files = {"config.json": b"{}", "model.safetensors": b"synthetic weights"}
        siblings = []
        for name, data in files.items():
            (root / name).write_bytes(data)
            siblings.append(
                SimpleNamespace(
                    rfilename=name,
                    size=len(data),
                    lfs={"sha256": hashlib.sha256(data).hexdigest()}
                    if name.endswith("safetensors")
                    else None,
                    blob_id=hashlib.sha1(
                        f"blob {len(data)}\0".encode() + data
                    ).hexdigest(),
                )
            )
        return SimpleNamespace(id="synthetic/model", sha="a" * 40, siblings=siblings)

    def verify(self, root, info):
        return module.verify_snapshot(
            root, info, repo_id="synthetic/model", revision="a" * 40
        )

    def test_git_and_lfs_files_are_both_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = self.verify(root, self.fixture(root))
            self.assertEqual(len(result["files_sha256"]), 2)

    def test_modified_weight_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            info = self.fixture(root)
            (root / "model.safetensors").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "hash or size"):
                self.verify(root, info)

    def test_other_revision_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            info = self.fixture(root)
            info.sha = "b" * 40
            with self.assertRaisesRegex(ValueError, "revision"):
                self.verify(root, info)

    def test_unlisted_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            info = self.fixture(root)
            (root / "extra.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Unlisted"):
                self.verify(root, info)

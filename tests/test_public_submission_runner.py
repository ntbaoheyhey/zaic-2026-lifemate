import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from public_submission_runner import portable_metadata


class PortableMetadataTests(unittest.TestCase):
    def test_only_paths_change_and_original_config_remains_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            original = {
                "config": {
                    "root": str(root / "data"),
                    "model": str(root / "models/x"),
                    "timeout": 30,
                    "output": "outputs/a.jsonl",
                },
                "source_sha256": {"file.py": "pin"},
            }
            converted = portable_metadata(original, root, root / "data")
            self.assertEqual(converted["config"]["root"], "$LIFEMATE_DATA_ROOT")
            self.assertEqual(converted["config"]["model"], "models/x")
            self.assertEqual(converted["config"]["timeout"], 30)
            self.assertEqual(converted["source_sha256"], original["source_sha256"])
            self.assertEqual(original["config"]["root"], str(root / "data"))

    def test_unknown_absolute_path_is_not_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with self.assertRaisesRegex(ValueError, "nonportable"):
                portable_metadata(
                    {"config": {"model": str(root / "other/model")}},
                    root / "repo",
                    root / "data",
                )

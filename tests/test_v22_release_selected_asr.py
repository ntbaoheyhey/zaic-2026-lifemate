import json
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

from v22_release_selected_asr import digest, locate, validate


class SelectedASRTests(unittest.TestCase):
    def fixture(self, path):
        path.mkdir()
        header = json.dumps(
            {"layer.weight": {"dtype": "F16", "shape": [2, 3], "data_offsets": [0, 12]}}
        ).encode()
        (path / "model.safetensors").write_bytes(
            struct.pack("<Q", len(header)) + header + b"\0" * 12
        )
        (path / "config.json").write_text("{}")
        return {
            "name": "W-PM",
            "kind": "whisper",
            "revision": "pinned-revision",
            "licence": "BSD-3-Clause",
            "release_date": "2023-10-01",
            "parameters_conservative": 6,
            "files_sha256": {p.name: digest(p) for p in path.iterdir()},
        }

    def test_resolves_exact_export_and_rejects_mutation_or_duplicate_mount(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "selected"
            record = self.fixture(source)
            self.assertEqual(locate(root, record), source.resolve())
            shutil.copytree(source, root / "duplicate")
            with self.assertRaisesRegex(ValueError, "one exact"):
                locate(root, record)
            shutil.rmtree(root / "duplicate")
            (source / "model.safetensors").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "one exact"):
                locate(root, record)

    def test_release_eligibility_count_and_file_containment(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            record = self.fixture(root / "model")
            for changes in (
                {"release_date": "2026-10-26"},
                {"parameters_conservative": 6_000_000_000 - 4_411_424_256},
                {"files_sha256": {**record["files_sha256"], "../outside.json": "hash"}},
            ):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    validate({**record, **changes})
            with self.assertRaisesRegex(ValueError, "conservative count"):
                locate(root, {**record, "parameters_conservative": 7})


if __name__ == "__main__":
    unittest.main()

import copy
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v24_release_collect import adopt, merge_contract
from v24_release_worker import digest, write_json


class MergeCollectionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.context, self.download = self.root / "context", self.root / "models"
        self.context.mkdir()
        source_file = self.context / "predict.sh"
        source_file.write_text("#!/bin/sh\nexit 0\n")
        self.source = {"status": "source-only", "source_commit": "invented-commit",
                       "packages": {"torch": "2.11.0"}, "controller": {"timeout": 30},
                       "source_sha256": {"predict.sh": digest(source_file)}}
        write_json(self.context / "release.json", self.source)
        models = {}
        for name in ("llm", "asr"):
            root = self.download / name
            root.mkdir(parents=True)
            write_json(root / "config.json", {"invented": True})
            header = json.dumps({"invented.weight": {
                "dtype": "F16", "shape": [1], "data_offsets": [0, 2]
            }}).encode()
            (root / "model.safetensors").write_bytes(struct.pack("<Q", len(header)) + header + b"\0\0")
            models[name] = {"parameters_conservative": 1,
                            "files_sha256": {p.name: digest(p) for p in root.iterdir()},
                            "files_bytes": {p.name: p.stat().st_size for p in root.iterdir()}}
        self.qualified = {**self.source, "status": "qualification", "models": models}
        self.qualified_path = self.root / "qualified-release.json"
        write_json(self.qualified_path, self.qualified)
        self.result = {"status": "MERGED_INFERENCE_ONLY", "models": models,
                       "source_commit": self.source["source_commit"],
                       "total_parameters_conservative": 2, "base_weights_exported": False,
                       "parity_measured": False, "release_sha256": digest(self.qualified_path)}
        self.runtime = {"visible_devices": 1, "mode": "merge",
                        "gpu": "Tesla T4", "torch": "2.11.0+cu130"}
        write_json(self.root / "merge-result.json", self.result)
        write_json(self.root / "runtime.json", self.runtime)
        counts = patch("v24_release_collect.COUNTS", {"llm": 1, "asr": 1})
        counts.start()
        self.addCleanup(counts.stop)

    def adopt(self):
        return adopt(self.context, self.download, self.qualified_path,
                     self.root / "merge-result.json", self.root / "runtime.json")

    def test_verified_inference_files_move_without_duplicate_or_source_change(self):
        source_bytes = (self.context / "predict.sh").read_bytes()
        result = self.adopt()
        self.assertEqual(result["status"], "MERGED_WEIGHTS_VERIFIED")
        self.assertFalse(result["parity_measured"])
        self.assertFalse(self.download.exists())
        self.assertEqual((self.context / "release.json").read_bytes(), self.qualified_path.read_bytes())
        self.assertEqual((self.context / "predict.sh").read_bytes(), source_bytes)
        self.assertTrue((self.context / "package/models/asr/model.safetensors").is_file())
        with self.assertRaises(ValueError):
            self.adopt()

    def test_tampered_tensor_or_extra_file_cannot_change_local_context(self):
        original = (self.context / "release.json").read_bytes()
        tensor = self.download / "asr/model.safetensors"
        tensor.write_bytes(tensor.read_bytes()[:-1] + b"x")
        with self.assertRaises(ValueError):
            self.adopt()
        self.assertEqual((self.context / "release.json").read_bytes(), original)
        self.assertFalse((self.context / "package/models").exists())
        (self.download / "llm/train-state.pt").write_bytes(b"unexpected training state")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.adopt()

    def test_changed_controller_or_unpinned_gpu_family_is_rejected(self):
        changed = copy.deepcopy(self.qualified)
        changed["controller"]["timeout"] = 50
        with self.assertRaisesRegex(ValueError, "controller"):
            merge_contract(self.source, changed, self.result, self.runtime)
        for update in ({"visible_devices": 2}, {"torch": "2.10.0"}, {"gpu": "cpu"}):
            with self.assertRaisesRegex(ValueError, "one T4"):
                merge_contract(self.source, self.qualified, self.result, {**self.runtime, **update})


if __name__ == "__main__":
    unittest.main()

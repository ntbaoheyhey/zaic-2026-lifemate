import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v22_release_reproduction import FORMAT, attach, digest
from v22_release_seal import qualification, seal


class ReleaseSealTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.directory = self.root / "release"
        self.directory.mkdir()
        code = self.directory / "inference.py"
        code.write_text("# Frozen inference fixture\n")
        pins = {"model.safetensors": "a" * 64}
        self.original = {
            "format": "v22-offline",
            "status": "qualification",
            "source_sha256": {"inference.py": digest(code)},
            "models": {name: {"files_sha256": pins} for name in ("llm", "asr")},
            "training_reproduction": "pending-frozen-selection",
            "watchdog_seconds": 30,
        }
        self.original_bytes = json.dumps(self.original).encode()
        self.original_path = self.root / "qualified-release.json"
        self.original_path.write_bytes(self.original_bytes)
        (self.directory / "release.json").write_bytes(self.original_bytes)
        self.parity = {
            "status": "PASS",
            "samples": 20,
            "exact": 19,
            "timeout_prefixes": 1,
            "differences": [{"allowed_timeout_prefix": True}],
            "release_sha256": hashlib.sha256(self.original_bytes).hexdigest(),
            "reference_asr_mode": "sample-batched",
            "offline_socket_guard": True,
        }
        self.parity_path = self.root / "parity.json"
        self.parity_path.write_text(json.dumps(self.parity))
        self.snapshot = self.root / "snapshot"
        manifest = {
            "format": FORMAT,
            "training_data_policy": "train-only",
            "inference_files_sha256": {name: pins for name in ("llm", "asr")},
            "stages": [],
        }
        for name in ("llm", "asr"):
            source = self.snapshot / "stages" / name / "train.py"
            source.parent.mkdir(parents=True)
            source.write_text("# Original training source\n")
            manifest["stages"].append(
                {
                    "id": name,
                    "component": name,
                    "seed": 2026,
                    "description": "Train the frozen model.",
                    "depends_on": [],
                    "source_files_sha256": {"train.py": digest(source)},
                    "output_files_sha256": pins,
                    "commands": [["python", "train.py"]],
                    "environment": {},
                    "resources": [
                        {
                            "url": "https://example.com/train/v1",
                            "revision": "v1",
                            "instructions": "Download the pinned training inputs.",
                            "files_sha256": {"data.jsonl": "b" * 64},
                        }
                    ],
                }
            )
        attach(self.directory, self.snapshot, manifest)

    def record(self):
        return json.loads((self.directory / "release.json").read_text())

    def test_qualified_inference_and_original_training_are_sealed_together(self):
        with patch("v22_release_seal.verify_payload") as verifier:
            result = seal(self.directory, self.original_path, self.parity_path)
        verifier.assert_called_once_with(self.directory.resolve())
        self.assertEqual(result["status"], "sealed")
        self.assertFalse(result["docker_built"])
        release = self.record()
        self.assertEqual(release["qualification"]["timeout_prefixes"], 1)
        for name in ("qualification/release.json", "qualification/parity.json"):
            self.assertEqual(
                release["source_sha256"][name], digest(self.directory / name)
            )
        self.assertEqual(
            (self.directory / "qualification/release.json").read_bytes(),
            self.original_bytes,
        )
        with self.assertRaisesRegex(ValueError, "unsealed"):
            seal(self.directory, self.original_path, self.parity_path)

    def test_different_model_config_or_inference_code_cannot_reuse_parity(self):
        for change in ("model", "config", "code"):
            with self.subTest(change=change):
                release = self.record()
                if change == "model":
                    release["models"]["llm"]["files_sha256"] = {"other": "c" * 64}
                elif change == "config":
                    release["watchdog_seconds"] = 50
                else:
                    release["source_sha256"]["inference.py"] = "c" * 64
                with self.assertRaisesRegex(ValueError, "changed after"):
                    qualification(release, self.original_bytes, self.parity)

    def test_failed_incomplete_or_unexplained_parity_is_rejected(self):
        for change in (
            {"status": "FAIL"},
            {"samples": 19},
            {"exact": 18},
            {"differences": []},
            {"differences": [{"allowed_timeout_prefix": False}]},
            {"release_sha256": "c" * 64},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                qualification(self.record(), self.original_bytes, self.parity | change)

    def test_changed_payload_cannot_be_executed_or_sealed(self):
        (self.directory / "inference.py").write_text("# Changed after parity\n")
        before = (self.directory / "release.json").read_bytes()
        with patch("v22_release_seal.verify_payload") as verifier:
            with self.assertRaises(ValueError):
                seal(self.directory, self.original_path, self.parity_path)
            verifier.assert_not_called()
        self.assertEqual(before, (self.directory / "release.json").read_bytes())

    def test_missing_training_or_failed_tensor_verification_keeps_release_unsealed(
        self,
    ):
        with (
            patch("v22_release_seal.verify_payload", side_effect=ValueError("tensor")),
            self.assertRaisesRegex(ValueError, "tensor"),
        ):
            seal(self.directory, self.original_path, self.parity_path)
        self.assertEqual(self.record()["status"], "qualification")
        changed = copy.deepcopy(self.record())
        changed["training_reproduction"] = "pending-frozen-selection"
        (self.directory / "release.json").write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "reproduction is missing"):
            seal(self.directory, self.original_path, self.parity_path)


if __name__ == "__main__":
    unittest.main()

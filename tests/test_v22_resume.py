import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from v22_resume import locate_resume
from v22_training import fingerprint, sha


class FlattenedResumeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.inputs = self.root / "inputs"
        self.flat = self.inputs / "checkpoint"
        self.flat.mkdir(parents=True)
        self.config = {"arm": {"epochs": 3}, "pool_pins": {"train": "fixed"}}
        self.payloads = {
            "adapter/adapter_config.json": b"{}",
            "adapter/adapter_model.safetensors": b"adapter fixture",
            "optimizer.pt": b"optimizer, scaler and RNG fixture",
            "training.json": b"training fixture",
            "input-provenance.json": b"provenance fixture",
        }
        for name, content in self.payloads.items():
            (self.flat / Path(name).name).write_bytes(content)
        self.receipt = {
            "fingerprint": fingerprint(self.config["arm"], self.config["pool_pins"]),
            "next_position": {"epoch": 0, "cursor": 3216, "sources_seen": 3216},
            "files_sha256": {
                name: hashlib.sha256(content).hexdigest()
                for name, content in self.payloads.items()
            },
        }
        self.destination = self.root / "restored"
        self.reseal_receipt()

    def reseal_receipt(self):
        path = self.flat / "resume-receipt.json"
        path.write_text(json.dumps(self.receipt))
        self.contract = {
            "receipt_sha256": sha(path),
            "next_position": self.receipt["next_position"],
        }

    def restore(self, destination=None):
        return locate_resume(
            self.inputs,
            self.contract,
            self.config,
            flat_destination=destination or self.destination,
        )

    def test_flat_dataset_restores_exact_state_with_explicit_opt_in(self):
        before = {p.name: p.read_bytes() for p in self.flat.iterdir()}
        with self.assertRaises(ValueError):
            locate_resume(self.inputs, self.contract, self.config)
        restored = self.restore()
        for name, content in self.payloads.items():
            self.assertEqual((restored / name).read_bytes(), content)
            self.assertFalse((restored / name).is_symlink())
        self.assertEqual(
            locate_resume(restored, self.contract, self.config), restored
        )
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.flat.iterdir()})
        with self.assertRaises(FileExistsError):
            self.restore()

    def test_corrupt_optimizer_or_ambiguous_source_cannot_create_staging(self):
        (self.flat / "optimizer.pt").write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "optimizer"):
            self.restore()
        self.assertFalse(self.destination.exists())
        (self.flat / "optimizer.pt").write_bytes(self.payloads["optimizer.pt"])
        shutil.copytree(self.flat, self.inputs / "duplicate")
        with self.assertRaisesRegex(ValueError, "one retained"):
            self.restore()
        self.assertFalse(self.destination.exists())

    def test_original_trainer_without_transition_helper_restores_exact_state(self):
        legacy = types.ModuleType("v22_training")
        legacy.fingerprint = fingerprint
        legacy.sha = sha
        source = Path(__file__).resolve().parents[1] / "scripts/v22_resume.py"
        spec = importlib.util.spec_from_file_location("legacy_resume_loader", source)
        loader = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {"v22_training": legacy}):
            spec.loader.exec_module(loader)
            restored = loader.locate_resume(
                self.inputs,
                self.contract,
                self.config,
                flat_destination=self.destination,
            )
            for name, content in self.payloads.items():
                self.assertEqual((restored / name).read_bytes(), content)
            self.config["pool_pins"]["train"] = "changed"
            with self.assertRaisesRegex(ValueError, "same arm"):
                loader.locate_resume(restored, self.contract, self.config)

    def test_flat_restore_preserves_containment_and_training_pins(self):
        with self.assertRaisesRegex(ValueError, "outside immutable"):
            self.restore(self.flat / "staging")
        self.assertFalse((self.flat / "staging").exists())
        self.config["pool_pins"]["train"] = "changed"
        with self.assertRaisesRegex(ValueError, "same arm"):
            self.restore()
        self.config["pool_pins"]["train"] = "fixed"
        self.receipt["files_sha256"]["../optimizer.pt"] = self.receipt[
            "files_sha256"
        ]["optimizer.pt"]
        self.reseal_receipt()
        with self.assertRaisesRegex(ValueError, "escapes"):
            self.restore()
        self.assertFalse(self.destination.exists())

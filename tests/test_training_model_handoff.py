import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from register_training_model import register, verify_files


class TrainingModelHandoffTests(unittest.TestCase):
    def test_existing_models_and_a_evaluation_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "models.json"
            path.write_text(json.dumps({"models": [{"id": "prior"}], "owner": "A"}))
            candidate = {
                "id": "new",
                "sha256": {"weights": "verified"},
                "ready_at": "first",
                "evaluated_by_A": None,
            }
            self.assertTrue(register(path, candidate))
            state = json.loads(path.read_text())
            state["models"][1]["evaluated_by_A"] = {"kept": True}
            path.write_text(json.dumps(state))
            before = path.read_bytes()
            self.assertFalse(register(path, {**candidate, "ready_at": "later"}))
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(state["owner"], "A")
            self.assertEqual(state["models"][0], {"id": "prior"})
            with self.assertRaisesRegex(ValueError, "different artifacts"):
                register(path, {**candidate, "sha256": {"weights": "changed"}})
            self.assertEqual(path.read_bytes(), before)

    def test_full_hashes_reject_tampered_or_extra_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            weight = root / "model.safetensors"
            weight.write_bytes(b"synthetic")
            hashes = {weight.name: hashlib.sha256(weight.read_bytes()).hexdigest()}
            verify_files(root, hashes)
            weight.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify_files(root, hashes)
            weight.write_bytes(b"synthetic")
            (root / "untracked.safetensors").touch()
            with self.assertRaises(ValueError):
                verify_files(root, hashes)

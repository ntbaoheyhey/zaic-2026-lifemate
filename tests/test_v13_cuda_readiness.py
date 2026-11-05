"""Label-free input contract; no model or GPU load."""

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v13_cuda_readiness import (
    PAYLOAD_FILES,
    synthetic_sequences,
    verify_payload,
    verify_sequences,
)


class RandomSequenceTests(unittest.TestCase):
    def test_exact_ladder_determinism_and_special_exclusion(self):
        sample = synthetic_sequences(range(40), [0, 3, 39])
        self.assertEqual(sample, synthetic_sequences(reversed(range(40)), [39, 3, 0]))
        self.assertEqual(
            [(r["length"], r["length"] - r["offset"]) for r in sample["rows"]],
            [(128, 2), (128, 64), (4096, 2), (4096, 128), (9000, 2), (9000, 128)],
        )
        for row in sample["rows"]:
            self.assertEqual(len(row["tokens"]), row["length"])
            self.assertFalse(set(row["tokens"]) & {0, 3, 39})
        verify_sequences(sample, range(40), [0, 3, 39])

    def test_rejects_tampering_and_vocabulary_changes(self):
        sample = synthetic_sequences(range(40), [0])
        for key, value in [
            ("offset", 1),
            ("tokens_sha256", "a" * 64),
            ("id", "private-row"),
        ]:
            altered = copy.deepcopy(sample)
            altered["rows"][0][key] = value
            with self.assertRaises(ValueError):
                verify_sequences(altered, range(40), [0])
        with self.assertRaises(ValueError):
            verify_sequences(sample, range(41), [0])
        with self.assertRaises(ValueError):
            synthetic_sequences([0, 1], [0])
        with self.assertRaises(ValueError):
            synthetic_sequences([True, 4], [])

    def test_payload_closed_inventory_integrity_and_regeneration(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in PAYLOAD_FILES:
                (root / name).write_text("")
            (root / "config.json").write_text(
                json.dumps(
                    {"ticket": "T-025", "purpose": "random-token-readiness-only"}
                )
            )
            (root / "vocabulary.json").write_text(
                json.dumps({"ids": [0, 1, 2], "special_ids": [0]})
            )
            (root / "synthetic.json").write_text(
                json.dumps(synthetic_sequences([0, 1, 2], [0]))
            )
            manifest = {
                "files_sha256": {
                    n: hashlib.sha256((root / n).read_bytes()).hexdigest()
                    for n in PAYLOAD_FILES
                }
            }
            (root / "manifest.json").write_text(json.dumps(manifest))
            verify_payload(root)
            (root / "private-targets.json").write_text("[]")
            with self.assertRaisesRegex(ValueError, "Unexpected payload"):
                verify_payload(root)
            (root / "private-targets.json").unlink()
            (root / "requirements.txt").write_text("tampered")
            with self.assertRaisesRegex(ValueError, "integrity"):
                verify_payload(root)


if __name__ == "__main__":
    unittest.main()

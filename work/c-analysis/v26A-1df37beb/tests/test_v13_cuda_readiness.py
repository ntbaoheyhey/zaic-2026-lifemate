"""Label-free input contract; no model or GPU load."""

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v13_cuda_readiness import (
    PAYLOAD_FILES,
    canonical_tokenizer,
    synthetic_sequences,
    verify_payload,
    verify_runtime_tokenizer,
    verify_sequences,
)


class TokenizerContractTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.vocabulary = {f"token{i}": i for i in range(40)}
        self.raw = {
            "model": {"vocab": self.vocabulary},
            "added_tokens": [{"id": 0, "content": "token0", "special": True}],
        }
        self.config = {
            "added_tokens_decoder": {
                "0": {"content": "token0", "special": True},
                "39": {"content": "token39", "special": True},
            },
            "additional_special_tokens": ["token3"],
            "pad_token": "token0",
            "eos_token": "token39",
            "extra_special_tokens": {"audio_token": "token4"},
        }
        self.pins = self.write_files()
        self.specials = [0, 3, 4, 39]
        self.document = synthetic_sequences(range(40), self.specials)

    def write_files(self):
        for name, value in [
            ("tokenizer.json", self.raw),
            ("tokenizer_config.json", self.config),
        ]:
            (self.root / name).write_text(json.dumps(value))
        return {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in self.root.iterdir()
        }

    def tokenizer(self, specials):
        tokenizer = Mock(all_special_ids=specials)
        tokenizer.get_vocab.return_value = self.vocabulary.copy()
        return tokenizer

    def test_named_and_unnamed_declared_specials_survive_api_underreporting(self):
        self.assertEqual(
            canonical_tokenizer(self.root, self.pins),
            (self.vocabulary, self.specials),
        )
        for specials in ([0], [0, 3, 4], self.specials):
            audit = verify_runtime_tokenizer(
                self.document, self.tokenizer(specials), self.root, self.pins
            )
            self.assertEqual(audit["canonical_special_ids"], self.specials)
            self.assertEqual(
                audit["runtime_omitted_special_ids"],
                sorted(set(self.specials) - set(specials)),
            )

    def test_underexcluded_frozen_sequences_are_rejected(self):
        incomplete = synthetic_sequences(range(40), [0, 3, 4])
        with self.assertRaisesRegex(ValueError, "frozen generator"):
            verify_runtime_tokenizer(
                incomplete, self.tokenizer([0]), self.root, self.pins
            )

    def test_unnamed_declared_special_is_still_excluded(self):
        self.config.pop("eos_token")
        pins = self.write_files()
        document = synthetic_sequences(range(40), [0, 3, 4])
        self.assertTrue(any(39 in row["tokens"] for row in document["rows"]))
        with self.assertRaisesRegex(ValueError, "frozen generator"):
            verify_runtime_tokenizer(document, self.tokenizer([0]), self.root, pins)
        verify_runtime_tokenizer(self.document, self.tokenizer([0]), self.root, pins)

    def test_runtime_unknown_special_and_identity_drift_rejected(self):
        with self.assertRaisesRegex(ValueError, "undeclared special"):
            verify_runtime_tokenizer(
                self.document, self.tokenizer([0, 2]), self.root, self.pins
            )
        tokenizer = self.tokenizer([0])
        tokenizer.get_vocab.return_value["token1"] = 2
        tokenizer.get_vocab.return_value["token2"] = 1
        with self.assertRaisesRegex(ValueError, "Runtime vocabulary"):
            verify_runtime_tokenizer(self.document, tokenizer, self.root, self.pins)

    def test_file_drift_and_missing_pins_rejected(self):
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            canonical_tokenizer(self.root, {})
        (self.root / "tokenizer.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            canonical_tokenizer(self.root, self.pins)

    def test_conflicting_declarations_and_missing_named_token_rejected(self):
        self.config["added_tokens_decoder"]["0"]["special"] = False
        with self.assertRaisesRegex(ValueError, "Conflicting token declaration"):
            canonical_tokenizer(self.root, self.write_files())
        self.config["added_tokens_decoder"]["0"]["special"] = True
        self.config["eos_token"] = "absent"
        with self.assertRaisesRegex(ValueError, "missing from vocabulary"):
            canonical_tokenizer(self.root, self.write_files())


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

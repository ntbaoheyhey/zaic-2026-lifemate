"""Reject incomplete or altered evidence before source-origin review."""

import tempfile
import unittest
from pathlib import Path

from source_provenance import check_coverage, check_witness, match_hashes, pinned, sha


class SourceProvenanceTests(unittest.TestCase):
    def test_missing_or_duplicate_findings_rejected(self):
        for actual in [[], ["x", "x"], ["y"]]:
            with self.assertRaises(ValueError):
                check_coverage(actual, {"x"})

    def test_exact_pin_and_symlink_policy(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source.py"
            path.write_bytes(b"original")
            self.assertEqual(pinned(path, sha(b"original")), b"original")
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                pinned(path, sha(b"original"))
            link = Path(temp) / "link.py"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                pinned(link, sha(b"changed"))

    def test_complete_words_and_unicode_escapes(self):
        phrase = "example"
        key = sha(phrase.encode())
        self.assertEqual(match_hashes(b"EXAMPLE", {key: phrase}, str.lower), {key})
        self.assertEqual(match_hashes(b"examples", {key: phrase}, str.lower), set())
        self.assertEqual(
            match_hashes(b"examp\\u006ce", {key: phrase}, str.lower), {key}
        )

    def test_witness_location_and_digest(self):
        assets = {"allowed.json": [{"description": "example text"}]}
        witness = {
            "asset": "allowed.json",
            "object_index": 0,
            "json_location": ["description"],
            "value_sha256": sha(b"example text"),
        }
        check_witness(witness, "example", assets, str.lower)
        with self.assertRaises(ValueError):
            check_witness(
                {**witness, "asset": "unapproved.json"}, "example", assets, str.lower
            )
        with self.assertRaises(ValueError):
            check_witness(
                {**witness, "value_sha256": sha(b"altered")},
                "example",
                assets,
                str.lower,
            )
        with self.assertRaises(ValueError):
            check_witness(witness, "absent", assets, str.lower)


if __name__ == "__main__":
    unittest.main()

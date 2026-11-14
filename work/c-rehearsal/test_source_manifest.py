"""Keep source-only rehearsal adaptation separate from model qualification."""

import copy
import unittest

from run import stub_manifest


class SourceManifestTests(unittest.TestCase):
    def test_explicit_source_only_stub_does_not_mutate_frozen_metadata(self):
        release = {"status": "source-only", "packages": {"torch": "pinned"}}
        before = copy.deepcopy(release)
        adapted, supplied = stub_manifest(release, "whisper")
        self.assertTrue(supplied)
        self.assertEqual(adapted["models"]["asr"]["kind"], "whisper")
        self.assertEqual(release, before)

    def test_missing_metadata_cannot_be_hidden_in_sealed_or_unknown_status(self):
        for status in ("sealed", "qualified", None):
            with self.subTest(status=status), self.assertRaises(ValueError):
                stub_manifest({"status": status}, "whisper")

    def test_missing_metadata_requires_explicit_stub_option(self):
        with self.assertRaises(ValueError):
            stub_manifest({"status": "source-only"})

    def test_recorded_asr_kind_is_preserved_and_conflict_is_rejected(self):
        release = {"status": "sealed", "models": {"asr": {"kind": "whisper"}}}
        adapted, supplied = stub_manifest(release)
        self.assertFalse(supplied)
        self.assertEqual(adapted["models"], release["models"])
        with self.assertRaises(ValueError):
            stub_manifest(release, "ctc")


if __name__ == "__main__":
    unittest.main()

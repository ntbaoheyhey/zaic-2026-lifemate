"""Ensure an origin verdict cannot hide incomplete or changed stage source."""

import copy
import tempfile
import unittest
from pathlib import Path

from dossier_manifest import attach_source_origin_review, digest


class SourceOriginManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        path = self.root / "stages/fit/script.py"
        path.parent.mkdir(parents=True)
        path.write_text("original = 1\n")
        pins = {"script.py": digest(path)}
        self.draft = {
            "stages": [{"id": "fit", "source_files_sha256": pins}],
            "pending_stages": [],
            "unresolved_fields": [],
        }
        self.review = {
            "status": "PASS_REVIEWED_ALLOWED_SOURCE_ORIGIN",
            "source_bytes_changed": False,
            "scanner_changed": False,
            "stage_source_files_sha256": {"fit": pins},
            "strict_scan_verdict": "fail",
        }

    def test_full_membership_preserves_raw_verdict(self):
        result = attach_source_origin_review(self.draft, self.root, self.review)
        self.assertTrue(result["complete_attachable"])
        self.assertEqual(result["strict_source_scan_verdict"], "fail")
        self.assertNotIn("complete_attachable", self.draft)

    def test_changed_missing_or_added_source_rejected(self):
        path = self.root / "stages/fit/script.py"
        path.write_text("modified = 2\n")
        with self.assertRaises(ValueError):
            attach_source_origin_review(self.draft, self.root, self.review)
        path.unlink()
        with self.assertRaises(ValueError):
            attach_source_origin_review(self.draft, self.root, self.review)
        path.write_text("original = 1\n")
        (path.parent / "extra.py").write_text("extra = 1\n")
        with self.assertRaises(ValueError):
            attach_source_origin_review(self.draft, self.root, self.review)

    def test_verdict_and_stage_coverage_required(self):
        for change in [
            {"status": "PASS_HASHES_ONLY"},
            {"scanner_changed": True},
            {"stage_source_files_sha256": {}},
        ]:
            with self.assertRaises(ValueError):
                attach_source_origin_review(
                    self.draft, self.root, {**self.review, **change}
                )

    def test_unresolved_non_source_evidence_rejected(self):
        draft = copy.deepcopy(self.draft)
        draft["unresolved_fields"] = ["Missing model output pin"]
        with self.assertRaises(ValueError):
            attach_source_origin_review(draft, self.root, self.review)


if __name__ == "__main__":
    unittest.main()

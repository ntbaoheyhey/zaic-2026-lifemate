"""Interrupted rehearsal evidence must not silently accept changed source."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from run import critical_source_pins, interrupted_source_evidence


class InterruptedSourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.file = self.source / "scripts/v24_release_fixture.py"
        self.file.parent.mkdir(parents=True)
        self.file.write_text("invented = 1\n")
        self.context = self.root / "context"
        self.context.mkdir()
        self.manifest = self.context / "release.json"
        self.manifest.write_text("{}\n")
        (self.root / "result").mkdir()
        self.receipt = self.root / "result/interrupt-source.json"
        self.receipt.write_text(
            json.dumps(
                {
                    "source_verified": False,
                    "source_mode": "live_source_with_verified_old_context_settings",
                    "critical_source_sha256": critical_source_pins(self.source),
                    "release_manifest_sha256": hashlib.sha256(
                        self.manifest.read_bytes()
                    ).hexdigest(),
                }
            )
        )

    def observe(self):
        return interrupted_source_evidence(self.root, self.source, self.context)

    def test_matching_live_source_does_not_claim_frozen_verification(self):
        result = self.observe()
        self.assertTrue(all(result["checks"].values()))
        self.assertFalse(result["source_verified"])

    def test_changed_deleted_and_added_sources_fail(self):
        self.file.write_text("invented = 2\n")
        self.assertFalse(self.observe()["checks"]["source_unchanged_during_case"])
        self.file.unlink()
        self.assertFalse(self.observe()["checks"]["source_unchanged_during_case"])
        self.file.write_text("invented = 1\n")
        self.file.with_name("v22_release_added.py").write_text("invented = 3\n")
        self.assertFalse(self.observe()["checks"]["source_unchanged_during_case"])

    def test_manifest_change_and_missing_receipt_fail(self):
        self.manifest.write_text('{"changed": true}\n')
        result = self.observe()
        self.assertFalse(result["checks"]["release_manifest_unchanged_during_case"])
        self.receipt.unlink()
        self.assertFalse(self.observe()["checks"]["interrupt_source_receipt_present"])


if __name__ == "__main__":
    unittest.main()

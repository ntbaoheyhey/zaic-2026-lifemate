"""Late deliveries and accepted batches cannot bypass intake deduplication."""

import json
import tempfile
import unittest
from pathlib import Path

from c_synth_delivery_guard import (
    rejected_replacement,
    require_unchanged_sources,
    source_pins,
)


class DeliveryGuardTests(unittest.TestCase):
    def test_late_delivery_and_changed_bytes_invalidate_staging(self):
        with tempfile.TemporaryDirectory() as folder:
            synth = Path(folder)
            accepted = synth / "accepted"
            accepted.mkdir()
            first = accepted / "c01-sources.jsonl"
            first.write_text("first source\n")
            pins = source_pins(synth)
            require_unchanged_sources(synth, pins)
            late = accepted / "c02-sources.jsonl"
            late.write_text("late source\n")
            with self.assertRaisesRegex(ValueError, "Prior deliveries changed"):
                require_unchanged_sources(synth, pins)
            late.unlink()
            first.write_text("changed source\n")
            with self.assertRaises(ValueError):
                require_unchanged_sources(synth, pins)

    def test_replacement_requires_exact_rejected_pin_and_no_upload(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            entry = {"batch": "c18", "sha256": "old-pin"}
            (base / "C2A.json").write_text(json.dumps({"synth_batches": [entry]}))
            answer = {
                "synth_feedback": [
                    {"batch": "c18", "status": "REJECTED", "input_sha256": "old-pin"}
                ]
            }
            path = base / "A2C.json"
            path.write_text(json.dumps(answer))
            self.assertEqual(rejected_replacement(base, "c21", "c18"), entry)
            with self.assertRaises(ValueError):
                rejected_replacement(base, "c18", "c18")
            answer["synth_feedback"][0]["input_sha256"] = "different-pin"
            path.write_text(json.dumps(answer))
            with self.assertRaises(ValueError):
                rejected_replacement(base, "c21", "c18")
            answer["synth_feedback"][0]["input_sha256"] = "old-pin"
            answer["synth_intake"] = {"uploaded_batches": ["c18"]}
            path.write_text(json.dumps(answer))
            with self.assertRaises(ValueError):
                rejected_replacement(base, "c21", "c18")


if __name__ == "__main__":
    unittest.main()

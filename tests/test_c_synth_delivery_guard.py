"""Late deliveries and accepted batches cannot bypass intake deduplication."""

import gzip
import json
import tempfile
import unittest
from pathlib import Path

from c_synth_delivery_guard import (
    iter_sources,
    rejected_replacement,
    require_unchanged_sources,
    source_pins,
)


class DeliveryGuardTests(unittest.TestCase):
    def test_archival_preserves_staged_pins_rows_and_replacement_exclusion(self):
        with tempfile.TemporaryDirectory() as folder:
            synth = Path(folder)
            accepted = synth / "accepted"
            accepted.mkdir()
            rows = [{"id": "syn-c-c01-000001", "audio_text": "Nhờ bạn tra giúp."}]
            first = accepted / "c01-sources.jsonl"
            first.write_text(json.dumps(rows[0], ensure_ascii=False) + "\n")
            second = accepted / "c02-sources.jsonl"
            second.write_text(json.dumps({"id": "syn-c-c02-000001"}) + "\n")
            pins = source_pins(synth)
            prior_rows = list(iter_sources(synth))
            archived = first.with_suffix(".jsonl.gz")
            archived.write_bytes(gzip.compress(first.read_bytes(), mtime=0))
            first.unlink()
            require_unchanged_sources(synth, pins)
            self.assertEqual(list(iter_sources(synth)), prior_rows)
            self.assertEqual(list(iter_sources(synth, exclude_batch="c02")), rows)
            self.assertEqual(
                list(iter_sources(synth, exclude_batch="c01")), prior_rows[1:]
            )
            archived.write_bytes(gzip.compress(b'{"id":"changed"}\n', mtime=0))
            with self.assertRaisesRegex(ValueError, "Prior deliveries changed"):
                require_unchanged_sources(synth, pins)

    def test_duplicate_plain_and_archived_sources_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            synth = Path(folder)
            accepted = synth / "accepted"
            accepted.mkdir()
            first = accepted / "c01-sources.jsonl"
            first.write_text('{"id":"one"}\n')
            first.with_suffix(".jsonl.gz").write_bytes(gzip.compress(first.read_bytes()))
            with self.assertRaisesRegex(ValueError, "Duplicate source representations"):
                source_pins(synth)
            with self.assertRaisesRegex(ValueError, "Duplicate source representations"):
                list(iter_sources(synth))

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

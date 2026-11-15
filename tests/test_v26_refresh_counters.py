"""Check trace provenance and partial watchdog warnings with invented data."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.v26_counters import digest
from scripts.v26_refresh_counters import (
    BASELINE,
    handoff_public_files,
    public_files,
    source_traces,
    update_bus,
)


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.public = self.root / "merged.jsonl"
        self.row = {"id": "invented", "tool_calls": [], "state_hash": "invented"}
        self.public.write_text(json.dumps(self.row) + "\n")
        self.trace = self.root / "public.traces.jsonl"
        self.trace.write_text('{"id":"invented","trace":[]}\n')
        self.prediction = self.root / "public.jsonl"
        self.prediction.write_bytes(self.public.read_bytes())
        self.index = {digest(self.trace): [self.trace]}

    def receipt(self):
        value = {
            "sha256": digest(self.public),
            "source_evidence": [
                {
                    "traces_sha256": digest(self.trace),
                    "predictions_sha256": digest(self.prediction),
                }
            ],
        }
        self.public.with_suffix(".validation.json").write_text(json.dumps(value))

    def test_public_discovery_keeps_staged_and_nested_paths(self):
        staged = Path("work/invented/public/measurement/public.jsonl")
        nested = Path("outputs/public/review/invented.jsonl")
        legacy = Path("outputs/public/legacy.jsonl")
        existing = {staged, nested, legacy}
        text = (
            f"Candidate remains under {staged}; no delivery requested.\n"
            f"| {nested} | measured |\n"
            "| legacy.jsonl | historical |\n"
            "unrelated.jsonl is an example, not a measured file.\n"
        )
        with patch.object(Path, "exists", lambda path: path in existing):
            self.assertEqual(set(public_files(text)), existing | {BASELINE})

    def test_public_discovery_rejects_escaping_paths(self):
        text = (
            "| /work/invented/absolute.jsonl | invalid |\n"
            "| work/../outside.jsonl | invalid |\n"
            "| outputs/public/../outside.jsonl | invalid |\n"
            "| missing.jsonl | historical |\n"
        )
        with patch.object(Path, "exists", return_value=False):
            self.assertEqual(
                set(public_files(text)),
                {BASELINE, Path("outputs/public/missing.jsonl")},
            )

    def test_no_go_measurement_is_discovered_without_markdown_path(self):
        path = "work/invented/public/recovery/public.jsonl"
        notice = {
            "metric": "public-measurement",
            "status": "NO-GO",
            "public_file": path,
        }
        self.assertEqual(handoff_public_files({"result": notice}), {Path(path)})
        self.assertNotIn(Path(path), public_files("Recovery delivery NO-GO."))

    def test_handoff_discovery_excludes_training_and_nonmeasurement_files(self):
        bus = {
            "training": {"metric": "training", "public_file": "work/train.jsonl"},
            "untyped": {"public_file": "outputs/public/untyped.jsonl"},
            "score": {"metric": "public-measurement", "public_file": "work/a.json"},
            "history": [],
        }
        self.assertEqual(handoff_public_files(bus), set())

    def test_handoff_discovery_rejects_absolute_and_escaping_paths(self):
        for name in ["/work/a.jsonl", "work/../a.jsonl", "outputs/private/a.jsonl"]:
            with self.subTest(path=name):
                self.assertEqual(
                    handoff_public_files(
                        {"result": {"metric": "public-measurement", "public_file": name}}
                    ),
                    set(),
                )

    def test_pinned_receipt_and_tampered_public(self):
        self.receipt()
        self.assertEqual(source_traces(self.public, self.index)[0], [self.trace])
        self.public.write_text(json.dumps({**self.row, "state_hash": "changed"}) + "\n")
        with self.assertRaisesRegex(ValueError, "Public bytes differ"):
            source_traces(self.public, self.index)

    def test_pinned_shard_cannot_be_replaced(self):
        self.receipt()
        self.prediction.write_text(json.dumps({**self.row, "id": "other"}) + "\n")
        with self.assertRaisesRegex(ValueError, "Shard predictions differ"):
            source_traces(self.public, self.index)

    def test_missing_pinned_trace_refused(self):
        self.receipt()
        with self.assertRaisesRegex(ValueError, "Pinned trace bytes unavailable"):
            source_traces(self.public, {})

    def test_historical_cover_includes_state_hash(self):
        self.assertEqual(source_traces(self.public, self.index)[0], [self.trace])
        self.prediction.write_text(
            json.dumps({**self.row, "state_hash": "changed"}) + "\n"
        )
        with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
            source_traces(self.public, self.index)

    def test_historical_ambiguous_cover_refused(self):
        other = self.root / "other"
        other.mkdir()
        trace = other / self.trace.name
        trace.write_text('{"id":"invented","trace":[],"elapsed_seconds":1}\n')
        (other / self.prediction.name).write_bytes(self.prediction.read_bytes())
        self.index[digest(trace)] = [trace]
        with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
            source_traces(self.public, self.index)

    def test_partial_watchdog_coverage_still_flags_observed_timeout(self):
        path = self.root / "C2A.json"
        path.write_text('{"existing_request":{"keep":true},"public_diffs":[]}')
        report = {
            "file": "invented.jsonl",
            "sha256": "invented",
            "report": str(self.public),
            "counters": {
                "spurious_write_proxy": 2,
                "timeouts_at_50s": None,
                "timeouts_at_50s_observed": 1,
            },
        }
        with patch("scripts.v26_refresh_counters.digest", return_value="fixture"):
            update_bus(path, [report], [], report)
            update_bus(path, [report], [], report)
        bus = json.loads(path.read_text())
        self.assertEqual(bus["existing_request"], {"keep": True})
        self.assertEqual(len(bus["public_diffs"]), 1)
        self.assertEqual(
            bus["v26_counter_flags"][0]["reasons"], ["timeouts@50 is nonzero"]
        )
        self.assertEqual(bus["v26_counter_flags"][0]["timeouts_at_50s_observed"], 1)
        self.assertIsNone(bus["v26_counter_flags"][0]["timeouts_at_50s"])


if __name__ == "__main__":
    unittest.main()

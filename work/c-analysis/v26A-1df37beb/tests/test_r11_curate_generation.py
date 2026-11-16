import copy
import json
import tempfile
import unittest
from pathlib import Path

from r11_curate_generation import curate, verified_source
from r11_curate_rationalization import row_digest
from r11_rationalize import digest

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


class GenerationCurationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.data = self.source / "stripped-trajectories.jsonl"
        self.rows = [
            {
                "id": f"train_1:r3:{trial}",
                "source_id": "train_1",
                "item": {"request": "Ghi chú mua sữa"},
                "steps": [{"action": {"name": "notes.add", "arguments": args}}],
                "replay_hash": "free-text-not-in-hash",
            }
            for trial, args in enumerate([{"text": "mua sữa"}, {"text": "mua bánh"}], 1)
        ]
        self.data.write_text("".join(json.dumps(r) + "\n" for r in self.rows))
        self.input = self.root / "remote-input.json"
        self.input.write_text("{}")
        self.report = {
            "job": "r3-test-shard",
            "sources": 1,
            "tasks": 4,
            "kept_unique_trajectories": 2,
            "non_gold_needing_semantic_review": 1,
            "input_and_observation_replay_verified": True,
            "details": [
                {
                    "id": r["id"],
                    "exact_gold_calls": i == 0,
                    "row_sha256": row_digest(r),
                }
                for i, r in enumerate(self.rows)
            ],
            "input_sha256": {str(self.input): digest(self.input)},
            "files_sha256": {str(self.data): digest(self.data)},
        }
        self.report_path = self.source / "report.json"
        atomic_json(self.report_path, self.report)
        self.review_path = self.root / "review.json"
        self.review = {
            "source_sha256": digest(self.data),
            "audit_sha256": digest(self.report_path),
            "decisions": [
                {
                    "id": self.rows[1]["id"],
                    "row_sha256": row_digest(self.rows[1]),
                    "keep": False,
                    "reason": "Requested milk; generated bread changes note meaning.",
                }
            ],
        }
        atomic_json(self.review_path, self.review)

    def test_hash_valid_semantic_error_is_removed_without_target_repair(self):
        output = self.root / "curated"
        result = curate(self.source, self.review_path, output)
        self.assertEqual(read_jsonl(output / "trajectories.jsonl"), self.rows[:1])
        self.assertEqual(result["excluded"], [self.rows[1]["id"]])
        self.assertEqual(read_jsonl(self.data), self.rows)
        self.assertEqual(result["non_gold_reviewed"], 1)

    def test_incomplete_or_stale_semantic_decisions_fail_before_output(self):
        for key, value in [
            ("decisions", []),
            ("source_sha256", "changed"),
            ("audit_sha256", "changed"),
        ]:
            atomic_json(self.review_path, {**self.review, key: value})
            with self.assertRaises(ValueError):
                curate(self.source, self.review_path, self.root / "bad")
            self.assertFalse((self.root / "bad").exists())

    def test_rehashed_target_cannot_bypass_per_row_audit(self):
        changed = copy.deepcopy(self.rows)
        changed[0]["steps"][0]["action"]["arguments"]["text"] = "changed"
        self.data.write_text("".join(json.dumps(r) + "\n" for r in changed))
        self.report["files_sha256"][str(self.data)] = digest(self.data)
        atomic_json(self.report_path, self.report)
        with self.assertRaisesRegex(ValueError, "inventory"):
            verified_source(self.source)

    def test_partial_replay_or_changed_remote_input_is_rejected(self):
        for key, value in [
            ("tasks", 3),
            ("input_and_observation_replay_verified", False),
            ("non_gold_needing_semantic_review", 0),
        ]:
            atomic_json(self.report_path, {**self.report, key: value})
            with self.assertRaises(ValueError):
                verified_source(self.source)
        atomic_json(self.report_path, self.report)
        self.input.write_text("changed")
        with self.assertRaises(ValueError):
            verified_source(self.source)


if __name__ == "__main__":
    unittest.main()

"""T028 duplicate occurrences preserve the real row and source identity."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from multi_epoch_plan import advance, initial_cursor, next_group
from v13_coverage_slots import exposure, index_corpus, paired_plans, paired_slots, sha


class CoverageSlotsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.rows = [
            {
                "id": f"source{i}:0",
                "source_id": f"source{i}",
                "input_mode": "asr" if i == 0 else "gold",
                "terminal": i % 2 == 0,
                "prompt": "ab",
                "completion": "c" * (i + 1),
                "prompt_tokens": 2,
                "completion_tokens": i + 1,
                "total_tokens": i + 3,
            }
            for i in range(11)
        ]
        self.eligible = {r["source_id"] for r in self.rows}
        self.proofs = {
            r["id"]: {
                "prompt_sha256": sha(r["prompt"].encode()),
                "completion_sha256": sha(r["completion"].encode()),
                **{
                    k: r[k]
                    for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                },
                "demonstration_sources": [],
            }
            for r in self.rows
        }
        self.path = self.root / "complete.jsonl"
        self.path.write_text("".join(json.dumps(r) + "\n" for r in self.rows))
        self.records = index_corpus(self.path, self.eligible, self.proofs)
        self.prefix = self.records[:9]

    def test_repeated_occurrences_preserve_bytes_and_source_identity(self):
        arms, selected = paired_slots(self.prefix, self.records, 2, self.eligible)
        by_id = {r["row_id"]: r for r in self.prefix}
        for slot in arms["repeat-control"][9:]:
            original = by_id[slot["row_id"]]
            self.assertTrue(all(slot[k] == v for k, v in original.items()))
            self.assertEqual(slot["occurrence"], "repeat:" + slot["row_id"])
            self.assertEqual(slot["input_mode"], "gold")
            with self.path.open("rb") as stream:
                stream.seek(slot["byte_offset"])
                self.assertEqual(
                    sha(stream.read(slot["byte_length"])), slot["row_sha256"]
                )
        self.assertEqual(len({r["occurrence"] for r in arms["repeat-control"]}), 11)
        ranks = [
            (sha(("t028-repeat:" + r["row_id"]).encode()), r["row_id"])
            for r in self.prefix
            if r["input_mode"] == "gold"
        ]
        self.assertEqual(
            [r["row_id"] for r in selected], [r[1] for r in sorted(ranks)[:2]]
        )

    def test_equal_slots_use_core_order_and_lr_with_distinct_source_ids(self):
        arms, _ = paired_slots(self.prefix, self.records, 2, self.eligible)
        plans, schedule = paired_plans(arms, {k: "f" * 64 for k in ("code", "render")})
        self.assertNotEqual(
            plans["repeat-control"].source_ids, plans["complete-coverage"].source_ids
        )
        for plan in plans.values():
            cursor = initial_cursor(plan)
            for row in schedule:
                group = next_group(plan, cursor)
                self.assertEqual(row["slots"], list(group.indices))
                self.assertEqual(row["lr"], group.learning_rate)
                cursor = advance(plan, cursor, optimizer_applied=True)
            self.assertIsNone(next_group(plan, cursor))
        self.assertEqual(len(schedule[-1]["slots"]), 3)
        self.assertNotEqual(
            exposure(arms["repeat-control"])["target_tokens"],
            exposure(arms["complete-coverage"])["target_tokens"],
        )

    def test_prefix_mutation_duplicate_rows_and_non_gold_suffix_refused(self):
        for key, value, index in [
            ("row_sha256", "changed", 0),
            ("row_id", "source0:0", 10),
            ("input_mode", "asr", 10),
        ]:
            rows = copy.deepcopy(self.records)
            rows[index][key] = value
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "eligible prefix"),
            ):
                paired_slots(self.prefix, rows, 2, self.eligible)

    def test_excluded_source_and_demo_leaks_refused(self):
        with self.assertRaisesRegex(ValueError, "excluded source"):
            index_corpus(self.path, self.eligible - {"source0"}, self.proofs)
        for demo in ("source0", "heldout"):
            proof = copy.deepcopy(self.proofs)
            proof["source0:0"]["demonstration_sources"] = [demo]
            with self.assertRaisesRegex(ValueError, "demonstration"):
                index_corpus(self.path, self.eligible, proof)
        with self.assertRaisesRegex(ValueError, "eligible prefix"):
            paired_slots(self.prefix, self.records, 2, self.eligible - {"source10"})

    def test_changed_target_or_same_length_token_proof_refused(self):
        for field, value in [
            ("completion_sha256", "0" * 64),
            ("completion_tokens", 99),
        ]:
            proof = copy.deepcopy(self.proofs)
            proof["source0:0"][field] = value
            with self.assertRaisesRegex(ValueError, "token proof"):
                index_corpus(self.path, self.eligible, proof)


if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path

from v24_mining_prepare import file_sha
from v24_mining_record import record


class MiningRecordTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.mining = self.repo / "mining"
        self.output = self.repo / "scored"
        self.bus = self.repo / "outputs/handoff/v22"
        self.bus.mkdir(parents=True)
        self.write(self.bus / "A2C.json", {"other": "preserve"})
        self.shards = []
        for index in range(2):
            job = f"fixture-{index}"
            plan = self.repo / "outputs/kaggle" / job / "launch/plan.local.json"
            scoring = self.mining / f"p{index}/scoring.jsonl"
            self.write(plan, {"training": False, "job": job})
            self.write(scoring, {"local": "labels"})
            self.shards.append(
                {
                    "job": job,
                    "index": index,
                    "rows": 2,
                    "ids": [f"syn-{index}-0", f"syn-{index}-1"],
                    "plan_sha256": file_sha(plan),
                    "scoring_sha256": file_sha(scoring),
                }
            )
        self.write(
            self.mining / "manifest.json",
            {"training": False, "rows": 4, "shards": self.shards},
        )

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value) + "\n")

    def finish(self, index, passed):
        shard = self.shards[index]
        collection = (
            self.repo / "outputs/kaggle" / shard["job"] / "collected/collection.json"
        )
        self.write(
            collection,
            {"job": shard["job"], "remote_status": "COMPLETE", "time": "fixture-time"},
        )
        rows = [
            {"id": sid, "job": shard["job"], "passed": value}
            for sid, value in zip(shard["ids"], passed, strict=False)
        ]
        folder = self.output / f"p{index}"
        folder.mkdir(parents=True)
        path = folder / "rows.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        self.write(
            folder / "report.json",
            {
                **shard,
                "checkpoint": "F5-c1646-alpha1",
                "collection_sha256": file_sha(collection),
                "rows_sha256": file_sha(path),
                "expected": 2,
                "measured": len(rows),
                "passed": sum(passed),
                "failed": sum(not value for value in passed),
                "unobserved_ids": shard["ids"][len(rows) :],
                "score": 100 * sum(passed) / len(rows),
                "timeouts": 0,
                "execution_errors": 0,
            },
        )

    def run_record(self):
        return record(self.repo, self.mining, self.output)

    def test_partial_delivery_and_retry_preserve_unobserved_rows_and_bus(self):
        self.finish(0, [True])
        first = self.run_record()
        self.assertEqual(
            (first["measured"], first["failed"], first["unobserved"]), (1, 0, 3)
        )
        self.assertEqual(first["status"], "IN_PROGRESS")
        self.assertEqual(self.run_record()["measurements_added"], 0)
        self.finish(1, [False, True])
        final = self.run_record()
        self.assertEqual(final["status"], "PARTIAL")
        self.assertEqual(
            (final["measured"], final["failed"], final["unobserved"]), (3, 1, 1)
        )
        self.assertNotEqual(first["path"], final["path"])
        self.assertTrue((self.repo / first["path"]).exists())
        self.assertEqual(file_sha(self.repo / final["path"]), final["sha256"])
        self.assertEqual(len((self.bus / "RESULTS.jsonl").read_text().splitlines()), 2)
        handoff = json.loads((self.bus / "A2C.json").read_text())
        self.assertEqual(handoff["other"], "preserve")
        self.assertEqual(handoff["hard_example_run"]["result_path"], final["path"])

    def test_changed_scoring_evidence_is_rejected_before_handoff(self):
        self.finish(0, [True])
        self.write(self.mining / "p0/scoring.jsonl", {"different": "labels"})
        with self.assertRaisesRegex(ValueError, "pinned terminal evidence"):
            self.run_record()
        self.assertFalse((self.bus / "RESULTS.jsonl").exists())

    def test_overlapping_sources_cannot_be_double_counted(self):
        self.shards[1]["ids"][0] = self.shards[0]["ids"][0]
        self.write(
            self.mining / "manifest.json",
            {"training": False, "rows": 4, "shards": self.shards},
        )
        with self.assertRaisesRegex(ValueError, "distinct synthetic"):
            self.run_record()


if __name__ == "__main__":
    unittest.main()

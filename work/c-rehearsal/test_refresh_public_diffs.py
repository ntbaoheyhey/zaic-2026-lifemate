"""Invented-only tests for the C22 inventory and safe handoff."""

import json
import tempfile
import unittest
from pathlib import Path

from public_diff import digest
from refresh_public_diffs import build_snapshot, publish, scored_inventory, table_scores


class RefreshTests(unittest.TestCase):
    def test_scores_require_explicit_public_cell(self):
        files = [{"file": f"outputs/public/invented-{x}.jsonl"} for x in "abcd"]
        text = """| File | A152 | Public |
|---|---|---|
| outputs/public/invented-a.jsonl | 80 | pending; adopt at 90 |
| outputs/public/invented-b.jsonl | 80 | 42.5 (user report) |
| outputs/public/invented-c.jsonl | 80 | scored 43.2; adopted |

| File | Identity |
|---|---|
| outputs/public/invented-d.jsonl | 99.1 |
"""
        self.assertEqual(
            set(table_scores(text, files)), {files[1]["file"], files[2]["file"]}
        )

    def test_score_status_is_hash_pinned_on_later_refresh(self):
        bus = {"public_pairwise_meta": {"files": {"original": {"status": "scored"}}}}
        files = [{"file": "outputs/public/invented.jsonl", "sha256": "replacement"}]
        scored, _ = scored_inventory(bus, files, "", [])
        self.assertNotIn("replacement", scored)

    def test_comparison_membership_never_implies_a_score(self):
        bus = {
            "public_diffs": [
                {"scored_comparisons": [{"file": "outputs/public/invented.jsonl"}]}
            ]
        }
        files = [{"file": "outputs/public/invented.jsonl", "sha256": "unreported"}]
        self.assertEqual(scored_inventory(bus, files, "", [])[0], set())

    def test_explicit_user_result_requires_a_file_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.jsonl"
            records = [
                {
                    "metric": "public_score",
                    "value": 50,
                    "source": "user_report",
                    "sha256": "a" * 64,
                },
                {
                    "metric": "public_ready",
                    "value": 50,
                    "source": "user_report",
                    "sha256": "b" * 64,
                },
                {
                    "metric": "public_score",
                    "value": 50,
                    "source": "estimate",
                    "sha256": "c" * 64,
                },
                {"metric": "public_score", "value": 50, "source": "user_report"},
            ]
            path.write_text("\n".join(json.dumps(x) for x in records))
            self.assertEqual(scored_inventory({}, [], "", [path])[0], {"a" * 64})

    def test_snapshot_preserves_other_fields_and_refreshes_every_file(self):
        def item(sha, calls):
            return {
                "file": sha + ".jsonl",
                "sha256": sha,
                "rows": [{"id": "invented", "tool_calls": calls}],
            }

        best = item("best", [{"name": "invented.act"}])
        one = item("one", [{"name": "sys.ask_missing_info"}])
        two = item("two", [{"name": "sys.ask_missing_info"}])
        bus = {
            "untouched": {"count": 123},
            "public_diffs": [
                {
                    "sha256": "one",
                    "time": "original",
                    "over_30s": 9,
                    "parent": {"file": "best.jsonl", "sha256": "best"},
                }
            ],
        }
        result = build_snapshot(
            bus,
            [best, one, two],
            best,
            {"invented": "new_apps"},
            {"best"},
            {},
            "refresh",
        )
        self.assertEqual(result["untouched"], bus["untouched"])
        self.assertNotIn("public_pairwise", bus)
        entry = next(x for x in result["public_diffs"] if x["sha256"] == "one")
        self.assertEqual(entry["time"], "original")
        self.assertEqual(entry["over_30s"], 9)
        self.assertEqual(entry["transitions"]["act_to_ask"], 1)
        self.assertEqual(entry["parent"]["transitions"]["act_to_ask"], 1)
        self.assertEqual(entry["near_duplicate_of"][0]["sha256"], "two")
        self.assertEqual(len(entry["unscored_comparisons"]), 1)
        self.assertEqual(len(result["public_pairwise"]), 3)

    def test_publish_rejects_unscanned_and_concurrent_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bus, staged, leak = [
                root / name for name in ("bus.json", "staged.json", "leak.json")
            ]
            bus.write_text('{"original": true}')
            original = digest(bus)
            staged.write_text('{"replacement": true}')
            leak.write_text(json.dumps({"leak_check": "pass", "files": []}))
            with self.assertRaises(ValueError):
                publish(bus, staged, leak, original)
            leak.write_text(
                json.dumps(
                    {
                        "leak_check": "pass",
                        "files": [{"path": str(staged), "sha256": digest(staged)}],
                    }
                )
            )
            bus.write_text('{"concurrent": true}')
            with self.assertRaises(ValueError):
                publish(bus, staged, leak, original)
            self.assertTrue(json.loads(bus.read_text())["concurrent"])
            publish(bus, staged, leak, digest(bus))
            self.assertTrue(json.loads(bus.read_text())["replacement"])


if __name__ == "__main__":
    unittest.main()

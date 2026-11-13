import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_jobs import digest
from v22_results import append_results, collected_rows, measurement_rows


class V22ResultsTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "arm_name": "D4",
            "arm": {"final_all_data": False},
            "asr_name": "ASR2",
        }
        self.summary = {
            "complete": True,
            "checkpoint": "c00001440",
            "arm": "D4",
            "sources_seen": 1440,
            "panel": "A152",
            "asr": "ASR2",
            "asr_kind": "qwen",
            "batch_all_sample_clips": True,
            "empty": 19,
            "value": 46.5,
            "timeouts": 0,
            "execution_errors": 0,
            "samples": 152,
            "watchdog": 50,
            "at_30": {
                "value": 44.5,
                "timeouts": 6,
                "execution_errors": 0,
                "samples": 152,
                "watchdog": 30,
            },
            "final_all_data": False,
        }

    def rows(self):
        return measurement_rows(self.summary, self.config, "fixture-job", "now", "pin")

    def test_preserves_paired_budgets_and_marks_all_data_as_alarm(self):
        rows = self.rows()
        self.assertEqual([r["metric"] for r in rows], ["A152@50", "A152@30"])
        self.assertEqual([r["value"] for r in rows], [46.5, 44.5])
        self.assertEqual([r["timeouts"] for r in rows], [0, 6])
        self.assertTrue(all(r["batch_all_sample_clips"] for r in rows))
        self.config["arm"]["final_all_data"] = True
        self.summary["final_all_data"] = True
        self.assertTrue(all(r["collapse_alarm_only"] for r in self.rows()))

    def test_smoke_subset_and_wrong_asr_are_not_full_panel_measurements(self):
        self.summary["samples"] = 12
        with self.assertRaisesRegex(ValueError, "complete registered panel"):
            self.rows()
        self.summary["samples"] = 152
        self.summary["asr"] = "different-model"
        with self.assertRaisesRegex(ValueError, "complete registered panel"):
            self.rows()

    def test_append_is_idempotent_preserves_b_and_detects_changed_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "RESULTS.jsonl"
            b_record = {"session": "B", "job": "asr", "metric": "CER", "value": 7}
            path.write_text(json.dumps(b_record) + "\n")
            rows = self.rows()
            self.assertEqual(append_results(path, rows), 2)
            self.assertEqual(append_results(path, rows), 0)
            self.assertEqual(json.loads(path.read_text().splitlines()[0]), b_record)
            changed = copy.deepcopy(rows)
            changed[0]["value"] += 1
            before = path.read_bytes()
            with self.assertRaisesRegex(ValueError, "different evidence"):
                append_results(path, changed)
            self.assertEqual(path.read_bytes(), before)

    def test_collection_keeps_completed_scores_from_error_run_and_checks_pin(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary = root / "fit/evaluation/c00001440/A152.summary.json"
            summary.parent.mkdir(parents=True)
            summary.write_text(json.dumps(self.summary))
            receipt = {
                "job": "fixture-job",
                "time": "now",
                "remote_status": "ERROR",
                "files_sha256": {
                    summary.relative_to(root).as_posix(): digest(summary.read_bytes())
                },
            }
            (root / "collection.json").write_text(json.dumps(receipt))
            plan = {"job": "fixture-job", "config": self.config, "smoke": False}
            self.assertEqual(len(collected_rows(plan, root)), 2)
            summary.write_text(json.dumps({**self.summary, "value": 90}))
            with self.assertRaisesRegex(ValueError, "differs from its receipt"):
                collected_rows(plan, root)

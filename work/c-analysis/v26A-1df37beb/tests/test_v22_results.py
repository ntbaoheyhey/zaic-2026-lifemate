import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_jobs import digest
from v22_results import append_results, collected_rows, measurement_rows
from v24_wave import verdict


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

    def wave_fixture(self, root, *, incomplete=False):
        config = {
            "arm_name": "F5-c",
            "arm": {"final_all_data": True},
            "asr_name": "W-PM",
            "wave_pilot": {
                "parent_sources": 1000,
                "sources": 720,
                "synth": False,
            },
        }
        receipt = {
            "job": "fixture-wave",
            "time": "now",
            "remote_status": "COMPLETE",
            "files_sha256": {},
        }

        def write(name, value):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))
            receipt["files_sha256"][name] = digest(path.read_bytes())

        parent, child = {}, {}
        for rows, sources, folder in (
            (parent, 1000, "fit/parent-evaluation"),
            (child, 1720, "fit/evaluation/c00001720"),
        ):
            for panel, count in (("H20", 20), ("A152", 152), ("SYNTH_HOLD", 100)):
                if incomplete and rows is child and panel == "SYNTH_HOLD":
                    continue
                summary = {
                    **copy.deepcopy(self.summary),
                    "checkpoint": f"c{sources:08d}",
                    "arm": "F5-c",
                    "sources_seen": sources,
                    "panel": panel,
                    "samples": count,
                    "asr": "W-PM" if panel == "A152" else "gold",
                    "value": 95 if panel == "SYNTH_HOLD" else 75,
                    "final_all_data": True,
                }
                rows[panel] = summary
                write(folder + "/" + panel + ".summary.json", summary)
        decision = {
            **verdict(child, parent, synth=False, parent_sources=1000),
            "checkpoint": "c00001720",
            "measurements": child,
            "parent_measurements": parent,
        }
        if incomplete:
            decision["reason"] = "pilot-evaluation-time-cap"
        write("fit/pilot-verdict.json", decision)
        (root / "collection.json").write_text(json.dumps(receipt))
        return (
            {"job": "fixture-wave", "config": config, "smoke": False},
            receipt,
            decision,
        )

    def test_wave_pilot_is_recorded_once_and_recomputed_from_pinned_panels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan, receipt, decision = self.wave_fixture(root)
            rows = collected_rows(plan, root)
            self.assertEqual(len(rows), 5)
            self.assertEqual(rows[-1]["metric"], "pilot_verdict")
            self.assertEqual(rows[-1]["value"], "pass")
            self.assertEqual(rows[-1]["sources_seen"], 1720)
            results = root / "RESULTS.jsonl"
            self.assertEqual(append_results(results, rows), 5)
            self.assertEqual(append_results(results, collected_rows(plan, root)), 0)
            decision["value"] = "fail"
            path = root / "fit/pilot-verdict.json"
            path.write_text(json.dumps(decision))
            receipt["files_sha256"]["fit/pilot-verdict.json"] = digest(
                path.read_bytes()
            )
            (root / "collection.json").write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "differs from measured verdict"):
                collected_rows(plan, root)

    def test_missing_pilot_evidence_is_not_a_measured_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan, _, _ = self.wave_fixture(root, incomplete=True)
            row = collected_rows(plan, root)[-1]
            self.assertEqual(row["pilot_status"], "INCOMPLETE")
            self.assertIsNone(row["value"])
            self.assertEqual(row["reason"], "pilot-evaluation-time-cap")

    def test_pilot_parent_measurements_cannot_change_after_collection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan, _, _ = self.wave_fixture(root)
            path = root / "fit/parent-evaluation/A152.summary.json"
            summary = json.loads(path.read_text())
            summary["value"] += 1
            path.write_text(json.dumps(summary))
            with self.assertRaisesRegex(ValueError, "pilot differs from its receipt"):
                collected_rows(plan, root)

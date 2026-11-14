"""Guard the measured-only handoff and deterministic coverage using invented rows."""

import copy
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from hard_examples import (
    digest,
    measured_failures,
    original_rows,
    publish_handoff,
    residual_source_jobs,
    source_jobs,
    stratified,
)


def outcome(sid, passed):
    return {
        "id": sid,
        "job": "invented-job",
        "passed": passed,
        "state_match": passed,
        "score": float(passed),
        "timed_out": False,
        "execution_error": False,
        "elapsed_seconds": 0.1,
    }


class HardExampleTests(unittest.TestCase):
    def test_dual_handoff_preserves_bus_fields_and_requires_exact_leak_pin(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("hard_examples.datetime") as clock,
        ):
            clock.now.return_value = datetime.fromisoformat("2026-11-14T15:00:00+07:00")
            root = Path(tmp)
            bus = root / "outputs/handoff/v22"
            path = bus / "C/hard-examples.jsonl"
            path.parent.mkdir(parents=True)
            path.write_text('{"id":"syn-invented-a"}\n')
            entry = {
                "path": str(path.relative_to(root)),
                "rows": 1,
                "sha256": digest(path),
                "leak_check": "pass",
                "time": "2026-11-14T15:00:00+07:00",
            }
            receipt = root / "leak.json"
            receipt.write_text(json.dumps({"leak_check": "pass", "files": []}))
            for name in ["C2A.json", "C2D.json"]:
                (bus / name).write_text('{"unrelated":{"keep":true}}\n')
            with self.assertRaises(ValueError):
                publish_handoff(root, entry, receipt)
            self.assertNotIn(
                "hard_examples", json.loads((bus / "C2A.json").read_text())
            )
            receipt.write_text(
                json.dumps(
                    {
                        "leak_check": "pass",
                        "files": [{"path": entry["path"], "sha256": entry["sha256"]}],
                    }
                )
            )
            publish_handoff(root, entry, receipt)
            publish_handoff(root, entry, receipt)
            for name in ["C2A.json", "C2D.json"]:
                value = json.loads((bus / name).read_text())
                self.assertEqual(value["hard_examples"], entry)
                self.assertEqual(value["unrelated"], {"keep": True})
            path.write_text('{"id":"syn-invented-b"}\n')
            with self.assertRaises(ValueError):
                publish_handoff(root, entry, receipt)

    def original_fixture(self, root):
        row = {
            "id": "syn-example-a",
            "parent_id": "syn-example-a",
            "view": "clean",
            "validation_row": {
                "id": "syn-example-a",
                "label": {"tool_calls": [{"name": "invented.save", "arguments": {}}]},
            },
        }
        path = root / "outputs/handoff/v22/synth/accepted/batch.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(row) + "\n")
        pin = digest(path)
        entry = {
            "batch": "example",
            "path": str(path.relative_to(root)),
            "sha256": pin,
            "leak_check": "pass",
        }
        manifest = {"batches": [{"batch": "example", "input_sha256": pin}]}
        return row, path, manifest, {"synth_batches": [entry]}

    def test_missing_rows_remain_unobserved(self):
        ids = ["syn-example-a", "syn-example-b", "syn-example-c"]
        manifest = {
            "training": False,
            "rows": 3,
            "shards": [{"rows": 3, "ids": ids, "job": "invented-job"}],
        }
        failed, counts = measured_failures(
            [outcome(ids[0], False), outcome(ids[1], True)], source_jobs(manifest)
        )
        self.assertEqual(failed, {ids[0]})
        self.assertEqual(
            counts,
            {"expected": 3, "measured": 2, "failed": 1, "passed": 1, "unobserved": 1},
        )

    def test_residual_job_only_fills_unobserved_original_sources(self):
        manifest, residual, previous, combined = self.residual_fixture()
        jobs = residual_source_jobs(
            manifest, "original-pin", residual, previous, combined
        )
        failed, counts = measured_failures(combined, jobs)
        self.assertEqual(failed, {"syn-example-a", "syn-example-b"})
        self.assertEqual(counts["unobserved"], 0)
        self.assertEqual(jobs["syn-example-a"], "invented-job")
        self.assertEqual(jobs["syn-example-b"], "residual-job")

    def residual_fixture(self):
        manifest = {
            "training": False,
            "rows": 2,
            "batches": ["pinned-batch"],
            "shards": [
                {
                    "rows": 2,
                    "ids": ["syn-example-a", "syn-example-b"],
                    "job": "invented-job",
                }
            ],
        }
        residual = {
            "training": False,
            "rows": 1,
            "batches": ["pinned-batch"],
            "original_manifest_sha256": "original-pin",
            "shards": [{"rows": 1, "ids": ["syn-example-b"], "job": "residual-job"}],
        }
        previous = [outcome("syn-example-a", False)]
        combined = copy.deepcopy(previous) + [
            {**outcome("syn-example-b", False), "job": "residual-job"}
        ]
        return manifest, residual, previous, combined

    def test_residual_repeated_sources_changed_measurements_and_lineage_fail(self):
        for problem in ["repeat", "foreign", "changed", "removed", "pin", "batch"]:
            with self.subTest(problem=problem):
                manifest, residual, previous, combined = self.residual_fixture()
                if problem in {"repeat", "foreign"}:
                    residual["shards"][0]["ids"] = [
                        "syn-example-a" if problem == "repeat" else "syn-foreign"
                    ]
                elif problem == "changed":
                    combined[0] = outcome("syn-example-a", True)
                elif problem == "removed":
                    combined.pop(0)
                elif problem == "pin":
                    residual["original_manifest_sha256"] = "other"
                else:
                    residual["batches"] = ["other"]
                with self.assertRaises(ValueError):
                    residual_source_jobs(
                        manifest, "original-pin", residual, previous, combined
                    )

    def test_ambiguous_or_inconsistent_measurements_fail_closed(self):
        row = outcome("syn-example-a", False)
        for change in [
            {"passed": "false"},
            {"score": float("nan")},
            {"job": "other-job"},
            {"state_match": True, "score": 1.0},
            {"elapsed_seconds": -1},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                measured_failures([{**row, **change}], {row["id"]: "invented-job"})
        with self.assertRaises(ValueError):
            measured_failures([row, row], {row["id"]: "invented-job"})

    def test_noninvented_or_duplicate_manifest_ids_are_rejected(self):
        for ids in [["unregistered-source"], ["syn-example-a", "syn-example-a"]]:
            manifest = {
                "training": False,
                "rows": len(ids),
                "shards": [{"rows": len(ids), "ids": ids, "job": "invented-job"}],
            }
            with self.assertRaises(ValueError):
                source_jobs(manifest)

    def test_original_labels_survive_and_current_exclusions_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row, _, manifest, handoff = self.original_fixture(root)
            candidates, _, excluded = original_rows(
                manifest, handoff, root, {row["id"]}
            )
            self.assertEqual(candidates, {row["id"]: row})
            self.assertEqual(excluded, 0)
            handoff["synth_quality_exclusions"] = {"row_ids": [row["id"]]}
            candidates, _, excluded = original_rows(
                manifest, handoff, root, {row["id"]}
            )
            self.assertEqual(candidates, {})
            self.assertEqual(excluded, 1)

    def test_changed_original_bytes_or_unaccepted_sources_fail_closed(self):
        for problem in ["changed_bytes", "outside_accepted", "leak_pending"]:
            with self.subTest(problem=problem), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                row, path, manifest, handoff = self.original_fixture(root)
                entry = handoff["synth_batches"][0]
                if problem == "changed_bytes":
                    path.write_text(path.read_text() + "\n")
                elif problem == "outside_accepted":
                    other = root / "unreviewed.jsonl"
                    other.write_bytes(path.read_bytes())
                    entry["path"] = str(other.relative_to(root))
                else:
                    entry["leak_check"] = "pending"
                with self.assertRaises(ValueError):
                    original_rows(manifest, handoff, root, {row["id"]})

    def test_absent_failure_is_not_filled_with_a_reconstructed_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, _, manifest, handoff = self.original_fixture(root)
            with self.assertRaises(ValueError):
                original_rows(manifest, handoff, root, {"syn-example-missing"})

    def test_stratification_preserves_labels_and_excludes_validator_rejections(self):
        rows, checks = [], []
        for app, count in [("large", 20), ("rare", 2)]:
            for i in range(count):
                rows.append(
                    {
                        "id": f"syn-{app}-{i}",
                        "validation_row": {
                            "meta": {"app": app, "family": "write"},
                            "label": {"tool_calls": []},
                        },
                    }
                )
                checks.append({"pass": True, "apps": [app], "family": "write"})
        checks[0] = {"pass": False, "reason": "BAD_LABEL"}
        before = copy.deepcopy(rows)
        selected, report = stratified(rows, checks, 8)
        repeated, _ = stratified(list(reversed(rows)), list(reversed(checks)), 8)
        self.assertEqual(selected, repeated)
        self.assertEqual(len(selected), 8)
        self.assertEqual(rows, before)
        self.assertNotIn(rows[0], selected)
        self.assertEqual(
            {r["validation_row"]["meta"]["app"] for r in selected}, {"large", "rare"}
        )
        self.assertEqual(report["rejected"], {"BAD_LABEL": 1})

    def test_limit_and_all_rejected_labels(self):
        rows = [
            {
                "id": f"syn-example-{i}",
                "validation_row": {"meta": {"app": "invented", "family": "write"}},
            }
            for i in range(3100)
        ]
        checks = [{"pass": True, "apps": ["invented"], "family": "write"}] * len(rows)
        selected, _ = stratified(rows, checks)
        self.assertEqual(len(selected), 3000)
        selected, report = stratified(
            rows[:2], [{"pass": False, "reason": "BAD_LABEL"}] * 2
        )
        self.assertEqual(selected, [])
        self.assertEqual(report["rejected"], {"BAD_LABEL": 2})


if __name__ == "__main__":
    unittest.main()

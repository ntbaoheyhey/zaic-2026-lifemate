"""Protect public merge coverage, actual calls, and frozen runtime provenance."""

import contextlib
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from collect_sub_main_e5 import collect
from cuda_latency import digest
from test_validate_submission import fixture, prediction, write_rows


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + "\n")


class CollectSubmissionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.enterContext(contextlib.chdir(self.root))
        self.data = self.root / "data"
        self.data.mkdir()
        fixture(self.data)
        self.ids = [f"synthetic-{i}" for i in range(634)]
        write_rows(
            self.data / "public_test/public_test.jsonl", [{"id": x} for x in self.ids]
        )
        self.jobs = []
        self.rows = []
        claims = []
        package = {"files_sha256": {"source.py": "frozen"}, "config": {"timeout": 30}}
        for index in range(3):
            job = self.root / f"part{index}"
            returned = job / "results"
            save(returned / "package.json", package)
            save(job / "expected-package.json", package)
            ids = self.ids[634 * index // 3 : 634 * (index + 1) // 3]
            pins = {
                "package_sha256": digest(returned / "package.json"),
                "runtime": {"dtype": "float16"},
            }
            selection = {
                "index": index,
                "count": 3,
                "samples": len(ids),
                "dataset_sha256": "public-input",
                "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
            }
            save(
                job / "run.json",
                {
                    "id": job.name,
                    "selection": selection,
                    "pins": pins,
                    "model": {"checkpoint": "checkpoint-000200"},
                },
            )
            save(
                returned / "predictions.run.json",
                {
                    **selection,
                    "status": "complete",
                    "mode": "live-audio-test",
                    "transcripts_sha256": None,
                    "config": {
                        "split": "public_test",
                        "package_sha256": pins["package_sha256"],
                        "device": pins["runtime"],
                        "controller": package["config"],
                    },
                    "source_sha256": package["files_sha256"],
                    "models": {
                        "llm": {"tensor_elements_conservative": 4539265536},
                        "asr": {"tensor_elements_conservative": 782426112},
                    },
                },
            )
            save(
                returned / "predictions.summary.json",
                {"samples": len(ids), "execution_errors": 0, "uncertain_tool_calls": 0},
            )
            save(
                returned / "sub-main-e5-summary.json",
                {
                    "pins": pins,
                    "make_submission": {"do_nothing_fills": 0},
                    "validate_submission": {"status": "PASS"},
                    "gate_passed": False,
                },
            )
            rows = [prediction(x) for x in ids]
            write_rows(returned / "predictions.jsonl", rows)
            write_rows(
                returned / "predictions.traces.jsonl",
                [
                    {
                        "id": x,
                        "executed_call_count": 1,
                        "timed_out": False,
                        "watchdog_seconds": 30,
                        "watchdog_kind": "spawn-process-sigkill",
                    }
                    for x in ids
                ],
            )
            self.jobs.append(job)
            self.rows.extend(rows)
            claims.append(
                {
                    "session": "S",
                    "job": job.name,
                    "status": "done",
                    "account": f"acc{index + 1}",
                    "gpu_hours_actual": 1.25,
                }
            )
        save(Path("outputs/handoff/kaggle-claims.json"), {"claims": claims})
        self.output = self.root / "output"

    def test_all_actual_calls_preserved_without_opening_environment(self):
        with patch(
            "lifemate.data.load_runtime", side_effect=AssertionError("must not replay")
        ):
            result = collect(self.data, self.jobs, self.output)
        merged = [
            json.loads(line)
            for line in (self.output / "submission.jsonl").read_text().splitlines()
        ]
        self.assertEqual(merged, self.rows)
        self.assertEqual(result["make_submission"]["do_nothing_fills"], 0)
        self.assertEqual(result["gpu_hours_total"], 3.75)
        self.assertEqual(result["samples"], 634)

    def test_missing_id_or_changed_actual_call_count_never_filled(self):
        path = self.jobs[1] / "results/predictions.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        for changed in (rows[:-1], [{**rows[0], "tool_calls": []}, *rows[1:]]):
            with self.subTest(rows=len(changed)), self.assertRaises(ValueError):
                write_rows(path, changed)
                collect(self.data, self.jobs, self.output)
            self.assertFalse(self.output.exists())

    def test_changed_controller_rejected_before_writing(self):
        path = self.jobs[1] / "results/predictions.run.json"
        run = json.loads(path.read_text())
        run["config"]["controller"] = {"timeout": 60}
        save(path, run)
        with self.assertRaisesRegex(ValueError, "frozen"):
            collect(self.data, self.jobs, self.output)
        self.assertFalse(self.output.exists())

    def test_unfinalized_accounting_does_not_leave_partial_submission(self):
        path = Path("outputs/handoff/kaggle-claims.json")
        claims = json.loads(path.read_text())
        claims["claims"][1]["status"] = "running"
        save(path, claims)
        with self.assertRaisesRegex(ValueError, "quota"):
            collect(self.data, self.jobs, self.output)
        self.assertFalse(self.output.exists())

"""Exercise the actual retrieval merge and submission conversion without a model."""

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from collect_retrieval_public import collect
from cuda_latency import digest
from retrieval_public_gate import public_reference
from test_collect_sub_main_e5 import save
from test_retrieval_public_gate import ARM, write_results
from test_retrieval_public_gate import fixture as gate_fixture
from test_validate_submission import fixture, prediction, write_rows


class CollectRetrievalPublicTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.data = self.root / "data"
        self.data.mkdir()
        fixture(self.data)
        self.ids = [f"synthetic-{index}" for index in range(634)]
        source = self.data / "public_test/public_test.jsonl"
        original = [{"id": sid} for sid in self.ids]
        write_rows(source, original)
        self.gate = self.root / "gate"
        self.gate.mkdir()
        _, record, run, old_report, package = gate_fixture(self.gate)
        package_bytes = (package / "package.json").read_bytes()
        run["config"]["package_sha256"] = hashlib.sha256(package_bytes).hexdigest()
        control = copy.deepcopy(run)
        control["finished_at"] = "control-complete"
        meta = json.loads(package_bytes)
        meta["template_sha256"] = record["frozen_package_sha256"]
        self.report = public_reference(
            record,
            meta,
            ARM,
            run,
            control,
            {
                "main-e5": old_report["retrieval"]["control"],
                ARM: old_report["retrieval"]["candidate"],
            },
            old_report["retrieval"]["paired"],
            old_report["retrieval"]["pin"],
        )
        self.score = write_results(self.gate, record, run, self.report)
        best = {
            **record["best_snapshot"],
            "id": "synthetic-promoted",
            "retrieval": {
                "arm": ARM,
                "reference_job": record["id"],
                "gate_run_fingerprint": self.report["gate_run_fingerprint"],
            },
        }
        self.best = self.root / "BEST.json"
        save(self.best, best)
        backend = {
            "entrypoint": "scripts/retrieval_submission_entrypoint.py",
            "retrieval_arm": ARM,
            "gate_run_fingerprint": self.report["gate_run_fingerprint"],
        }
        self.jobs, self.rows = [], []
        for index in range(2):
            job = self.root / f"part{index}"
            returned = job / "results"
            returned.mkdir(parents=True)
            (returned / "package.json").write_bytes(package_bytes)
            ids = self.ids[index * 317 : (index + 1) * 317]
            payload = "".join(json.dumps({"id": sid}) + "\n" for sid in ids).encode()
            selection = {
                "index": index,
                "count": 2,
                "samples": 317,
                "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
                "dataset_sha256": hashlib.sha256(payload).hexdigest(),
                "original_dataset_sha256": digest(source),
            }
            plan = {
                "job_id": job.name,
                "candidate_snapshot": best,
                "selection": selection,
                "backend": backend,
                "quality_gate_passed": True,
                "smoke_only": False,
                "trial_authorization": None,
            }
            save(job / "payload/public-plan.json", plan)
            save(returned / "public-plan.json", plan)
            receipt = job / "terminal.json"
            save(
                receipt,
                {
                    "status": "COMPLETE",
                    "exit": 0,
                    "account": "synthetic-account",
                    "kernel_slug": "synthetic/" + job.name,
                },
            )
            save(
                job / "run.json",
                {
                    **plan,
                    "id": job.name,
                    "status": "COMPLETE",
                    "account": "synthetic-account",
                    "kernel_slug": "synthetic/" + job.name,
                    "last_status_receipt": str(receipt),
                    "gate_id": self.report["id"],
                    "gate_run_fingerprint": self.report["gate_run_fingerprint"],
                },
            )
            public_run = copy.deepcopy(run)
            public_run.update(**selection, mode="live-audio-test")
            public_run["config"]["split"] = "public_test"
            save(returned / "predictions.run.json", public_run)
            save(
                returned / "predictions.summary.json",
                {
                    "samples": 317,
                    "execution_errors": 0,
                    "uncertain_tool_calls": 0,
                    "validation": {"unknown_state_hashes": 0},
                },
            )
            rows = [prediction(sid) for sid in ids]
            write_rows(returned / "predictions.jsonl", rows)
            write_rows(
                returned / "predictions.traces.jsonl",
                [
                    {
                        "id": sid,
                        "executed_call_count": 1,
                        "timed_out": sid == self.ids[0],
                        "watchdog_seconds": 30,
                        "watchdog_kind": "spawn-process-sigkill",
                        "retrieval_arm": ARM,
                        "retrieval_pin": self.report["retrieval"]["pin"],
                    }
                    for sid in ids
                ],
            )
            self.jobs.append(job)
            self.rows.extend(rows)
        self.output = self.root / "collected"

    def collect(self):
        return collect(
            self.data,
            self.jobs,
            self.gate,
            self.score,
            ARM,
            self.best,
            self.output,
        )

    def test_complete_merge_preserves_timeout_calls_without_toolenv_or_fills(self):
        with patch(
            "lifemate.data.load_runtime", side_effect=AssertionError("no replay")
        ):
            result = self.collect()
        self.assertEqual(result["make_submission"]["do_nothing_fills"], 0)
        self.assertEqual(result["validate_submission"]["status"], "PASS")
        self.assertEqual(result["validate_submission"]["timeouts"], 1)
        actual = [
            json.loads(line)
            for line in (self.output / "predictions.jsonl").read_text().splitlines()
        ]
        self.assertEqual(actual, self.rows)
        with self.assertRaisesRegex(ValueError, "existing output"):
            self.collect()

    def test_unfinished_kernel_and_wrong_kernel_receipt_are_rejected_before_writes(
        self,
    ):
        path = self.jobs[0] / "terminal.json"
        receipt = json.loads(path.read_text())
        for changed in ({"status": "RUNNING"}, {"kernel_slug": "synthetic/other"}):
            with self.subTest(changed=changed):
                save(path, {**receipt, **changed})
                with self.assertRaises(ValueError):
                    self.collect()
                self.assertFalse(self.output.exists())

    def test_missing_prediction_is_never_filled(self):
        path = self.jobs[1] / "results/predictions.jsonl"
        path.write_text("\n".join(path.read_text().splitlines()[:-1]) + "\n")
        with self.assertRaises(ValueError):
            self.collect()
        self.assertFalse(self.output.exists())

    def test_changed_public_content_cannot_reuse_valid_ids(self):
        source = self.data / "public_test/public_test.jsonl"
        rows = [{"id": sid, "history": []} for sid in self.ids]
        write_rows(source, rows)
        with self.assertRaisesRegex(ValueError, "Original public input"):
            self.collect()
        self.assertFalse(self.output.exists())

    def test_silent_e5_fallback_rejected_before_writes(self):
        path = self.jobs[0] / "results/predictions.traces.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows[1]["retrieval_arm"] = "main-e5"
        write_rows(path, rows)
        with self.assertRaisesRegex(ValueError, "retained retrieval policy"):
            self.collect()
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()

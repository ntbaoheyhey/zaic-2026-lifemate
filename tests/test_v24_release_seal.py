import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from v22_release_guideline import notebook
from v24_release_parity import notebook_execution, run_binding
from v24_release_qualification import ids_sha256
from v24_release_seal import aggregate, qualification


class ReleaseSealTests(unittest.TestCase):
    def setUp(self):
        self.release = {
            "status": "qualification", "format": "v22-offline", "source_commit": "a" * 40,
            "qualification_panel": {"format": "v24-public634"},
            "reference_public_sha256": "b" * 64,
            "models": {"llm": {"sha256": "c" * 64}, "asr": {"sha256": "d" * 64}},
            "source_sha256": {"package/entry.py": "e" * 64},
        }
        self.original = json.dumps(self.release).encode()
        self.release_sha = hashlib.sha256(self.original).hexdigest()
        self.parity = {
            "format": "v24-full634-parity", "status": "PASS",
            "source_commit": self.release["source_commit"],
            "qualified_release_sha256": self.release_sha,
            "runtime_binding": {"status": "PASS", "release_sha256": self.release_sha,
                                "gpu_measurement": True},
            "p50": {"samples": 634, "identical": 634, "all_identical": True, "differences": []},
            "p30": {"samples": 634, "identical": 633, "production_evidence_pass": True,
                    "unexpected": [], "production_evidence_issues": [],
                    "deadline_prefixes": [{"id": "fixture-private-detail"}],
                    "production_timing": {"max_seconds": 28.5}},
            "notebook": {"samples": 317, "predictions_identical": 317,
                         "all_predictions_identical": True, "full_shard_verified": True},
            "notebook_execution": {"cells_executed": 4, "all_cells_unchanged": True},
            "files_sha256": {"reference": "b" * 64, "p50": "1" * 64,
                             "p30": "2" * 64, "notebook": "3" * 64},
            "p50_t4_timing": {"max_seconds": 40.0},
        }
        self.parity["kit_validation"] = {
            key: {"exit_code": 0, "prediction_sha256": self.parity["files_sha256"][key]}
            for key in ("p50", "p30", "notebook")
        }

    def test_complete_bound_receipt_can_qualify_but_aggregate_contains_no_sample_ids(self):
        self.assertEqual(qualification(self.release, self.original, self.parity), self.release)
        result = aggregate(self.parity, "f" * 64)
        self.assertEqual(result["p30_deadline_prefixes"], 1)
        self.assertNotIn("fixture-private-detail", json.dumps(result))
        self.assertFalse(result["rtx5090_timing_measured"])

    def test_missing_gpu_or_stale_source_and_model_receipts_cannot_qualify(self):
        for path, value in (
            (("runtime_binding", "gpu_measurement"), False),
            (("runtime_binding", "release_sha256"), "old"),
            (("source_commit",), "old"),
            (("files_sha256", "reference"), "other"),
            (("qualified_release_sha256",), "old"),
        ):
            parity = copy.deepcopy(self.parity)
            target = parity
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                qualification(self.release, self.original, parity)
        for key, value in (("source_sha256", {"package/entry.py": "changed"}),
                           ("models", {"llm": "changed"})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                qualification({**self.release, key: value}, self.original, self.parity)

    def test_partial_panel_unknown_state_or_failed_kit_cannot_qualify(self):
        for path, value in (
            (("p50", "identical"), 633), (("p30", "production_evidence_pass"), False),
            (("p30", "identical"), 632), (("notebook", "samples"), 316),
            (("notebook_execution", "cells_executed"), 3),
            (("kit_validation", "p30", "exit_code"), 1),
            (("kit_validation", "p50", "prediction_sha256"), "other"),
        ):
            parity = copy.deepcopy(self.parity)
            target = parity
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                qualification(self.release, self.original, parity)

    def test_run_binding_rejects_wrong_shard_cpu_mode_and_production_soft_stop_in_p50(self):
        rows = [{"id": str(index)} for index in range(317)]
        receipt = {"release_sha256": self.release_sha, "split": "public_test",
                   "cpu_smoke": False, "qualification_only": True,
                   "qualification_shard": 0, "samples": 317,
                   "selection_sha256": ids_sha256(rows), "watchdog_seconds": 50,
                   "internal_seconds": 0, "output_time_unit": "milliseconds"}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.json"
            path.write_text(json.dumps(receipt))
            run_binding(path, rows, self.release_sha, seconds=50, shard=0)
            for key, value in (("internal_seconds", 27), ("cpu_smoke", True),
                               ("qualification_shard", 1), ("release_sha256", "old"),
                               ("samples", 316), ("qualification_only", False)):
                path.write_text(json.dumps({**receipt, key: value}))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    run_binding(path, rows, self.release_sha, seconds=50, shard=0)

    def test_notebook_execution_requires_unchanged_actual_cells_not_only_predictions(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, executed = (Path(tmp) / name for name in ("source.ipynb", "executed.ipynb"))
            original = notebook()
            source.write_text(json.dumps(original))
            pin = hashlib.sha256(source.read_bytes()).hexdigest()
            result = copy.deepcopy(original)
            for index, cell in enumerate(result["cells"], 1):
                cell["execution_count"] = index
            executed.write_text(json.dumps(result))
            self.assertEqual(notebook_execution(source, executed, pin)["cells_executed"], 4)
            for key, value in (("execution_count", None),
                               ("source", ["print('changed')"]),
                               ("outputs", [{"output_type": "error"}])):
                changed = copy.deepcopy(result)
                changed["cells"][0][key] = value
                executed.write_text(json.dumps(changed))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    notebook_execution(source, executed, pin)


if __name__ == "__main__":
    unittest.main()

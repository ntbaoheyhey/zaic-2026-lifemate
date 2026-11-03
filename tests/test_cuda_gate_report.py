import copy
import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_audio import summarize_audio
from cuda_gate_report import decide_gate, verify_evidence
from prepare_kaggle_v5_audio import apply_best_snapshot
from prepare_submission_package import best_config


class CudaGateReportTests(unittest.TestCase):
    def fixture(self, n=152):
        ids = [f"synthetic-{i}" for i in range(n)]
        best = {
            "id": "synthetic",
            "commit": "pinned",
            "controller": "native",
            "flags": [],
            "inference": {
                "timeout": 30,
                "max_steps": 10,
                "max_tokens": 256,
                "context_limit": 16384,
            },
            "llm": {"model_key": "qwen3.5-4b", "adapter": None},
            "asr": {
                "model_key": "qwen3-asr",
                "context": "none",
                "postprocess": "none",
                "language": "Vietnamese",
                "max_tokens": 256,
            },
        }
        config, _ = best_config(best)
        package = {
            "best_id": best["id"],
            "best_commit": best["commit"],
            "config": config,
            "model_key": best["llm"]["model_key"],
            "fewshot": {"source_pin": {"hash": "fixed"}},
            "files_sha256": {"scripts/entrypoint.py": "frozen"},
            "model": {"repo_id": "synthetic-llm", "revision": "fixed"},
            "asr": {"repo_id": "synthetic-asr", "revision": "fixed"},
        }
        predictions = [
            {"id": sid, "tool_calls": [], "state_hash": "known"} for sid in ids
        ]
        traces = [
            {
                "id": sid,
                "elapsed_seconds": 10,
                "timed_out": False,
                "watchdog_seconds": 30,
                "watchdog_kind": "spawn-process-sigkill",
                "actual_llm_parameters": 4_000_000_000,
                "actual_asr_parameters": 600_000_000,
                "memory": {"cuda_peak_allocated_gib": 10},
            }
            for sid in ids
        ]
        device = {
            "gpu_name": "Tesla T4",
            "dtype": "float16",
            "torch_version": "pinned",
            "cuda_version": "pinned",
            "packages": {"transformers": "pinned"},
        }
        summary = {
            **summarize_audio(predictions, traces, ids),
            **device,
            "conservative_tensor_total": 4_600_000_000,
        }
        run = {
            "mode": "live-audio",
            "status": "complete",
            "samples": n,
            "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
            "transcripts_sha256": None,
            "source_sha256": copy.deepcopy(package["files_sha256"]),
            "config": {
                "split": "train",
                "controller": copy.deepcopy(config),
                "device": device,
            },
            "models": {
                "llm": {
                    "manifest": package["model"],
                    "tensor_elements_conservative": 4_000_000_000,
                },
                "asr": {
                    "manifest": package["asr"],
                    "tensor_elements_conservative": 600_000_000,
                },
            },
        }
        return [
            predictions,
            traces,
            summary,
            run,
            package,
            best,
            ids,
            {"hash": "fixed"},
        ]

    def test_gate_boundaries_and_no_smoke_promotion(self):
        measured = verify_evidence(*self.fixture())
        measured["timeouts"] = 3
        self.assertTrue(decide_gate(measured, 14, 15)["passed"])
        measured["timeouts"] = 4
        self.assertFalse(decide_gate(measured, 14, 15)["passed"])
        measured["timeouts"] = 0
        self.assertFalse(decide_gate(measured, 13.999, 15)["passed"])
        for count in (2, 20):
            with self.subTest(smoke=count):
                smoke = verify_evidence(*self.fixture(count))
                self.assertFalse(decide_gate(smoke, 100, 0)["passed"])

    def test_partial_reordered_or_mismatched_sources_fail(self):
        for kind in ("partial", "reordered", "source", "config", "selection", "gold"):
            data = self.fixture()
            if kind == "partial":
                data[0].pop()
            elif kind == "reordered":
                data[0].reverse()
            elif kind == "source":
                data[3]["source_sha256"]["scripts/entrypoint.py"] = "changed"
            elif kind == "config":
                data[3]["config"]["controller"]["max_tokens"] = 128
            elif kind == "selection":
                data[3]["selection_sha256"] = "different"
            else:
                data[3]["transcripts_sha256"] = "gold"
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                verify_evidence(*data)

    def test_forged_summary_or_watchdog_is_rejected(self):
        for key, value in (("timeouts", 0), ("watchdog_seconds", 40)):
            data = self.fixture()
            data[1][0]["timed_out"] = True
            data[1][0]["watchdog_seconds"] = value if key == "watchdog_seconds" else 30
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_evidence(*data)

    def test_errors_or_unknown_states_never_pass(self):
        measured = verify_evidence(*self.fixture())
        for key in ("execution_errors", "uncertain_tool_calls"):
            with self.subTest(key=key):
                self.assertFalse(decide_gate({**measured, key: 1}, 100, 0)["passed"])
        measured["validation"]["unknown_state_hashes"] = 1
        self.assertFalse(decide_gate(measured, 100, 0)["passed"])

    def test_missing_or_excess_real_cuda_tensor_count_is_rejected(self):
        for value in (None, 5_000_000_000):
            data = self.fixture()
            for trace in data[1]:
                if value is None:
                    trace.pop("actual_llm_parameters")
                else:
                    trace["actual_llm_parameters"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                verify_evidence(*data)

    def test_new_finetune_cannot_reuse_base_model_gate(self):
        data = self.fixture()
        data[5]["asr"]["local_model"] = "models/new-ft"
        with self.assertRaisesRegex(ValueError, "merged-checkpoint"):
            verify_evidence(*data)

    def test_invalid_score_rejected(self):
        measured = verify_evidence(*self.fixture())
        for value in (float("nan"), float("inf"), -1, 101):
            with self.assertRaises(ValueError):
                decide_gate(measured, value, 15)

    def test_cuda_budget_change_requires_frozen_declaration_and_keeps_best(self):
        data = self.fixture()
        best_before = copy.deepcopy(data[5])
        override = {"max_tokens": 128}
        data[4] = apply_best_snapshot(data[4], data[5], data[7], override)
        data[3]["config"]["controller"] = copy.deepcopy(data[4]["config"])
        with self.assertRaises(ValueError):
            verify_evidence(*data)
        self.assertEqual(verify_evidence(*data, override)["samples"], 152)
        self.assertEqual(data[5], best_before)
        data[4]["cuda_runtime_overrides"]["max_tokens"] = 64
        with self.assertRaisesRegex(ValueError, "frozen deployment"):
            verify_evidence(*data, override)

    def test_cuda_budget_exception_cannot_change_watchdog_model_or_increase_budget(
        self,
    ):
        for override in (
            {"timeout": 40},
            {"model": "other"},
            {"max_tokens": 256},
            {"max_tokens": 512},
            {"max_tokens": 0},
            {"max_tokens": True},
            {"max_tokens": 128.0},
            ["max_tokens"],
        ):
            data = self.fixture()
            with self.subTest(override=override), self.assertRaises(ValueError):
                apply_best_snapshot(data[4], data[5], data[7], override)

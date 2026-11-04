import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_audio import summarize_audio
from cuda_gate_report import (
    decide_gate,
    frozen_soft_deadline,
    latency_report,
    verify_evidence,
    verify_reference,
)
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

    def reference(self, score=15):
        return {
            "id": "synthetic-A-control",
            "platform": "kaggle",
            "provenance_verified": True,
            "samples": 152,
            "cuda_score_with_recorded_timeouts": score,
            "gate_run_fingerprint": "verified-run",
        }

    def test_gate_boundaries_and_no_smoke_promotion(self):
        measured = verify_evidence(*self.fixture())
        measured["timeouts"] = 3
        self.assertTrue(decide_gate(measured, 14, self.reference())["passed"])
        measured["timeouts"] = 4
        self.assertFalse(decide_gate(measured, 14, self.reference())["passed"])
        measured["timeouts"] = 0
        self.assertFalse(decide_gate(measured, 13.999, self.reference())["passed"])
        for count in (2, 20):
            with self.subTest(smoke=count):
                smoke = verify_evidence(*self.fixture(count))
                self.assertFalse(decide_gate(smoke, 100, self.reference(0))["passed"])

    def test_soft_deadline_requires_matching_frozen_configuration(self):
        data = self.fixture(20)
        data[4]["config"]["soft_deadline_seconds"] = 24.0
        data[3]["config"]["controller"] = copy.deepcopy(data[4]["config"])
        with self.assertRaises(ValueError):
            verify_evidence(*data)
        with tempfile.TemporaryDirectory() as directory:
            frozen = Path(directory) / "expected-package.json"
            frozen.write_text(json.dumps(data[4]))
            record = {
                "frozen_package_sha256": hashlib.sha256(frozen.read_bytes()).hexdigest()
            }
            deployment = Path(directory) / "run.json"
            seconds = frozen_soft_deadline(deployment, record, data[4])
            measured = verify_evidence(*data, soft_deadline_seconds=seconds)
            self.assertEqual(measured["samples"], 20)
            self.assertFalse(decide_gate(measured, 100)["passed"])
            changed = copy.deepcopy(data[4])
            changed["config"]["soft_deadline_seconds"] = 25.0
            with self.assertRaisesRegex(ValueError, "configuration"):
                frozen_soft_deadline(deployment, record, changed)
            frozen.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, "original frozen"):
                frozen_soft_deadline(deployment, record, changed)
            frozen.unlink()
            with self.assertRaisesRegex(ValueError, "original frozen"):
                frozen_soft_deadline(deployment, record, data[4])

    def test_soft_deadline_does_not_allow_other_changes_or_invalid_budget(self):
        for change in (
            {"soft_deadline_seconds": 30},
            {"soft_deadline_seconds": -1},
            {"soft_deadline_seconds": float("nan")},
            {"soft_deadline_seconds": 24, "max_steps": 11},
            {"soft_deadline_seconds": 24, "timeout": 31},
            {"soft_deadline_seconds": 24, "block_repeated_calls": True},
        ):
            with self.subTest(change=change):
                data = self.fixture(20)
                data[4]["config"].update(change)
                data[3]["config"]["controller"] = copy.deepcopy(data[4]["config"])
                with self.assertRaises(ValueError):
                    verify_evidence(
                        *data, soft_deadline_seconds=change["soft_deadline_seconds"]
                    )

    def test_control_does_not_require_a_new_frozen_deadline_artifact(self):
        data = self.fixture()
        self.assertIsNone(frozen_soft_deadline("missing/run.json", {}, data[4]))
        self.assertEqual(verify_evidence(*data)["samples"], 152)

    def test_mac_missing_or_smoke_reference_cannot_authorize_full152(self):
        measured = verify_evidence(*self.fixture())
        gate = decide_gate(measured, 100)
        self.assertFalse(gate["passed"])
        self.assertIn("requires-matching-Kaggle152-reference", gate["reasons"])
        for reference in (
            0,
            {**self.reference(), "platform": "mac"},
            {**self.reference(), "samples": 20},
            {**self.reference(), "provenance_verified": False},
        ):
            with self.subTest(reference=reference), self.assertRaises(ValueError):
                decide_gate(measured, 100, reference)

    def comparison_fixture(self):
        candidate = {
            **self.reference(),
            "best_sha256": "best",
            "configuration": {"timeout": 30},
            "cuda_runtime_overrides": {},
            "selection_sha256": "ids",
            "input_sha256": "input",
            "package_sha256": "models-source-bank",
            "runtime": {
                "gpu_name": "Tesla T4",
                "dtype": "float16",
                "torch_version": "2.11.0+cu130",
                "cuda_version": "13.0",
                "packages": {"transformers": "5.13.0"},
            },
            "requirements_sha256": "pip-freeze",
        }
        return candidate

    def test_reference_binds_ids_dtype_gpu_and_dependency_versions(self):
        candidate = self.comparison_fixture()
        verify_reference(candidate, copy.deepcopy(candidate))
        for key in (
            "selection_sha256",
            "input_sha256",
            "requirements_sha256",
        ):
            changed = copy.deepcopy(candidate)
            changed[key] = "different"
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_reference(candidate, changed)
        for key, value in (
            ("gpu_name", "A100"),
            ("dtype", "bfloat16"),
            ("torch_version", "different"),
            ("cuda_version", "different"),
            ("packages", {"transformers": "different"}),
        ):
            changed = copy.deepcopy(candidate)
            changed["runtime"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_reference(candidate, changed)

    def test_control_may_differ_in_model_or_controller_with_verified_provenance(self):
        candidate = self.comparison_fixture()
        reference = copy.deepcopy(candidate)
        reference.update(
            best_sha256="base-ASR-control",
            package_sha256="control-models-source-bank",
            configuration={"timeout": 30, "fewshot_token_budget": 2048},
        )
        candidate["configuration"]["fewshot_token_budget"] = 1024
        candidate["cuda_runtime_overrides"] = {"fewshot_token_budget": 1024}
        comparison = verify_reference(candidate, reference)
        self.assertEqual(
            comparison["changed_fields"],
            [
                "best_sha256",
                "configuration",
                "cuda_runtime_overrides",
                "package_sha256",
            ],
        )
        self.assertFalse(comparison["identical_candidate_claim"])

    def test_comparison_rejects_incomplete_or_unverified_either_run(self):
        for side in (0, 1):
            for key, value in (
                ("provenance_verified", False),
                ("platform", "mac"),
                ("samples", 20),
                ("best_sha256", None),
                ("configuration", {}),
                ("package_sha256", None),
            ):
                pair = [self.comparison_fixture(), self.comparison_fixture()]
                pair[side][key] = value
                with self.subTest(side=side, key=key), self.assertRaises(ValueError):
                    verify_reference(*pair)

    def test_matching_but_missing_runtime_versions_cannot_authorize_comparison(self):
        for key in ("torch_version", "cuda_version", "packages", "gpu_name", "dtype"):
            candidate = self.comparison_fixture()
            del candidate["runtime"][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_reference(candidate, copy.deepcopy(candidate))

    def latency_fixture(self):
        metrics = {
            "details": [
                {
                    "id": f"sample-{i}",
                    "score": 1.0 if i < 5 else 0.0,
                    "state_match": i < 5,
                    "gold_calls": 0 if i < 10 else 1,
                }
                for i in range(152)
            ]
        }
        evidence = {
            **self.comparison_fixture(),
            "models_sha256": "same-ASR2-and-LLM",
            "selection_sha256": hashlib.sha256(
                "\n".join(d["id"] for d in metrics["details"]).encode()
            ).hexdigest(),
            "cuda_score_with_recorded_timeouts": 500 / 152,
            "timeouts": 0,
            "execution_errors": 0,
            "p95_seconds": 29.0,
        }
        return evidence, copy.deepcopy(evidence), metrics, copy.deepcopy(metrics)

    def test_latency_requires_two_seconds_or_three_timeouts_with_score_guard(self):
        candidate, control, metrics, old_metrics = self.latency_fixture()
        candidate["p95_seconds"] = 27.0
        report = latency_report(candidate, control, metrics, old_metrics)
        self.assertTrue(report["passed"])
        self.assertFalse(report["best_updated"])
        self.assertEqual(report["paired"]["ci95"], [0, 0])
        candidate["p95_seconds"] = 27.001
        self.assertFalse(
            latency_report(candidate, control, metrics, old_metrics)["passed"]
        )
        control["timeouts"] = 3
        for d in old_metrics["details"][-3:]:
            d["timed_out"] = True
        self.assertTrue(
            latency_report(candidate, control, metrics, old_metrics)["passed"]
        )

    def test_latency_lower_confidence_bound_is_strict_and_timeout_scores_count(self):
        candidate, control, metrics, old_metrics = self.latency_fixture()
        candidate["p95_seconds"] = 25.0
        with patch(
            "cuda_gate_report.paired_bootstrap", return_value={"ci95": [-1.0, 1.0]}
        ):
            self.assertFalse(
                latency_report(candidate, control, metrics, old_metrics)["passed"]
            )
        metrics["details"][0]["timed_out"] = True
        candidate["cuda_score_with_recorded_timeouts"] = 400 / 152
        candidate["timeouts"] = 1
        result = latency_report(candidate, control, metrics, old_metrics)
        self.assertLess(result["paired"]["delta_points"], 0)
        self.assertFalse(result["checks"]["ci95_lower_above_minus_one"])

    def test_soft_deadline_cannot_trade_even_small_score_loss_for_latency(self):
        candidate, control, metrics, old_metrics = self.latency_fixture()
        candidate["p95_seconds"] = 25.0
        metrics["details"][0]["score"] = 0.9
        candidate["cuda_score_with_recorded_timeouts"] = 490 / 152
        # This small real paired loss passes the older latency tolerance.
        report = latency_report(candidate, control, metrics, old_metrics)
        self.assertTrue(report["passed"])
        for seconds in (24.0, 27.5):
            candidate["configuration"]["soft_deadline_seconds"] = seconds
            report = latency_report(candidate, control, metrics, old_metrics)
            self.assertTrue(report["checks"]["ci95_lower_above_minus_one"])
            self.assertFalse(report["checks"]["soft_deadline_no_score_regression"])
            self.assertFalse(report["passed"])
        metrics["details"][0]["score"] = 1.0
        candidate["cuda_score_with_recorded_timeouts"] = 500 / 152
        self.assertTrue(
            latency_report(candidate, control, metrics, old_metrics)["passed"]
        )

    def test_latency_rejects_model_changes_and_preserves_empty_timeout_guards(self):
        candidate, control, metrics, old_metrics = self.latency_fixture()
        candidate["p95_seconds"] = 25.0
        candidate["models_sha256"] = "different-ASR"
        self.assertFalse(
            latency_report(candidate, control, metrics, old_metrics)["checks"][
                "same_models"
            ]
        )
        candidate["models_sha256"] = control["models_sha256"]
        candidate["timeouts"] = 4
        self.assertFalse(
            latency_report(candidate, control, metrics, old_metrics)["checks"][
                "timeouts_increase_at_most_three"
            ]
        )
        for d in metrics["details"][:3]:
            d["score"] = 0.0
        candidate["cuda_score_with_recorded_timeouts"] = 200 / 152
        self.assertFalse(
            latency_report(candidate, control, metrics, old_metrics)["checks"][
                "empty_regression_at_most_two"
            ]
        )

    def test_latency_rejects_unbound_partial_duplicate_or_forged_scores(self):
        for change in ("id", "partial", "duplicate", "aggregate"):
            candidate, control, metrics, old_metrics = self.latency_fixture()
            if change == "id":
                metrics["details"][0]["id"] = "other"
            elif change == "partial":
                metrics["details"].pop()
            elif change == "duplicate":
                metrics["details"][0]["id"] = metrics["details"][1]["id"]
            else:
                candidate["cuda_score_with_recorded_timeouts"] = 100
            with self.subTest(change=change), self.assertRaises(ValueError):
                latency_report(candidate, control, metrics, old_metrics)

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
                self.assertFalse(
                    decide_gate({**measured, key: 1}, 100, self.reference(0))["passed"]
                )
        measured["validation"]["unknown_state_hashes"] = 1
        self.assertFalse(decide_gate(measured, 100, self.reference(0))["passed"])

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
                decide_gate(measured, value, self.reference())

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

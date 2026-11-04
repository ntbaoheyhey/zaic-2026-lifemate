import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from kaggle_public_gate import frozen_backend_plan, validate_public_smoke
from kaggle_public_shards import require_public_reference


class PublicGateTests(unittest.TestCase):
    def test_historical_mac_gate_cannot_authorize_new_public_or_docker(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, run, report, _ = self.fixture(Path(tmp))
            for key in ("policy", "reference_platform", "reference_run_fingerprint"):
                changed = copy.deepcopy(report)
                changed["gate"].pop(key)
                with self.subTest(key=key), self.assertRaises(ValueError):
                    require_public_reference(run, changed)

    def trial_fixture(self, root):
        notebook, deployment, run, report, package = self.fixture(root)
        document = json.loads(notebook.read_text())
        document["cells"][0]["source"] = [
            line.replace("SAMPLES = 152", "SAMPLES = 20")
            for line in document["cells"][0]["source"]
        ]
        notebook.write_text(json.dumps(document))
        deployment["notebook_sha256"] = hashlib.sha256(
            notebook.read_bytes()
        ).hexdigest()
        deployment["samples"] = run["samples"] = report["samples"] = 20
        report.update(
            gate={"passed": False, "reasons": ["requires-152-dev-A-audio"]},
            operational_smoke_passed=False,
            execution_errors=0,
            watchdog_seconds=30,
            timeouts=3,
        )
        report["gate_run_fingerprint"] = hashlib.sha256(
            json.dumps(run, sort_keys=True).encode()
        ).hexdigest()
        auth = {
            "user_approved": True,
            "scope": "single-ungated-public-trial",
            "approved_at": "2026-11-04T07:00:00+07:00",
            "job_id": "synthetic-public",
            "reference_id": report["id"],
            "reference_fingerprint": report["gate_run_fingerprint"],
        }
        return (notebook, deployment, run, report, package), auth

    def fixture(self, root, entrypoint="cuda_cached.py", dtype_policy=None):
        package = root / "package"
        (package / "scripts").mkdir(parents=True)
        source = package / "scripts" / entrypoint
        source.write_text("# frozen synthetic source\n")
        hashes = {
            "scripts/" + entrypoint: hashlib.sha256(source.read_bytes()).hexdigest()
        }
        (package / "package.json").write_text(
            json.dumps(
                {
                    "files_sha256": hashes,
                    "requires_model_download": True,
                    "config": {"controller": "native", "timeout": 30},
                }
            )
        )
        template = hashlib.sha256((package / "package.json").read_bytes()).hexdigest()
        settings = {
            "ENTRYPOINT": entrypoint,
            "SAMPLES": 152,
            "ARMS": ["b1"],
            "CUDA_ATTENTION": "memory-efficient",
            "LINEAR_KERNELS": "fla",
            "FAST_REQUIREMENTS": ["flash-linear-attention==0.6.0", "fla-core==0.6.0"],
            "FAST_ARM": "b1-fla",
        }
        notebook = root / "notebook.ipynb"
        notebook.write_text(
            json.dumps(
                {
                    "cells": [
                        {
                            "cell_type": "code",
                            "source": [
                                f"{name} = {value!r}\n"
                                for name, value in settings.items()
                            ],
                        }
                    ]
                }
            )
        )
        run = {
            "samples": 152,
            "mode": "live-audio",
            "status": "complete",
            "config": {
                "controller": {"timeout": 30},
                "split": "train",
                "device": {"attention_backend": "memory-efficient", "gpu": "T4"},
                "package_sha256": "sealed",
            },
            "source_sha256": hashes,
            "models": {"llm": "pinned", "asr": "pinned"},
        }
        if dtype_policy is not None:
            run["config"]["device"]["dtype_policy"] = dtype_policy
        report = {
            "id": "synthetic-gate",
            "samples": 152,
            "provenance_verified": True,
            "gate": {
                "passed": True,
                "reasons": [],
                "policy": "kaggle-only-v7",
                "reference_platform": "kaggle",
                "reference_run_fingerprint": "verified-reference",
            },
            "template_sha256": template,
            "gate_run_fingerprint": hashlib.sha256(
                json.dumps(run, sort_keys=True).encode()
            ).hexdigest(),
            "package_sha256": "sealed",
            "configuration": run["config"]["controller"],
            "runtime": run["config"]["device"],
        }
        deployment = {
            "id": report["id"],
            "samples": 152,
            "frozen_package_sha256": template,
            "notebook_sha256": hashlib.sha256(notebook.read_bytes()).hexdigest(),
        }
        return notebook, deployment, run, report, package

    def test_frozen_backend_comes_from_measured_notebook(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self.fixture(Path(tmp))
            plan = frozen_backend_plan(*args)
            self.assertEqual(plan["entrypoint"], "scripts/cuda_cached.py")
            self.assertEqual(plan["cuda_attention"], "memory-efficient")
            self.assertIsNone(plan["cuda_dtype"])

    def test_trial_needs_explicit_approval_and_does_not_mark_failed_gate_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, auth = self.trial_fixture(Path(tmp))
            before = copy.deepcopy(args[3])
            with self.assertRaises(ValueError):
                frozen_backend_plan(*args)
            plan = frozen_backend_plan(*args, trial_authorization=auth)
            self.assertEqual(plan["entrypoint"], "scripts/cuda_cached.py")
            self.assertEqual(args[3], before)
            for change in (
                {"user_approved": False},
                {"scope": "all-future-runs"},
                {"reference_fingerprint": "other-run"},
                {"reference_id": "other-reference"},
            ):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    frozen_backend_plan(*args, trial_authorization={**auth, **change})
            (args[-1] / plan["entrypoint"]).write_text("# unmeasured change\n")
            with self.assertRaises(ValueError):
                frozen_backend_plan(*args, trial_authorization=auth)

    def test_trial_still_blocks_incomplete_or_unverified_execution(self):
        for change in ("incomplete", "error", "unverified", "watchdog"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                args, auth = self.trial_fixture(Path(tmp))
                run, report = args[2:4]
                if change == "incomplete":
                    run["status"] = "running"
                    report["gate_run_fingerprint"] = hashlib.sha256(
                        json.dumps(run, sort_keys=True).encode()
                    ).hexdigest()
                    auth["reference_fingerprint"] = report["gate_run_fingerprint"]
                elif change == "error":
                    report["execution_errors"] = 1
                elif change == "unverified":
                    report["provenance_verified"] = False
                else:
                    report["watchdog_seconds"] = 60
                with self.assertRaises(ValueError):
                    require_public_reference(run, report, auth)

    def test_trial_smoke_allows_timeouts_but_blocks_changed_models_and_uncertain_calls(
        self,
    ):
        with tempfile.TemporaryDirectory() as tmp:
            args, auth = self.trial_fixture(Path(tmp))
            reference, report = args[2:4]
            smoke = copy.deepcopy(reference)
            smoke["samples"] = 5
            summary = {
                "samples": 5,
                "execution_errors": 0,
                "uncertain_tool_calls": 0,
                "validation": {"unknown_state_hashes": 0},
                "watchdog_seconds": 30,
                "timeouts": 2,
            }
            self.assertEqual(
                validate_public_smoke(
                    summary, smoke, reference, report, trial_authorization=auth
                ),
                "PASS_WITH_TIMEOUT_WARNINGS",
            )
            with self.assertRaises(ValueError):
                validate_public_smoke(
                    {**summary, "uncertain_tool_calls": 1},
                    smoke,
                    reference,
                    report,
                    trial_authorization=auth,
                )
            smoke["models"]["asr"] = "unmeasured"
            with self.assertRaises(ValueError):
                validate_public_smoke(
                    summary, smoke, reference, report, trial_authorization=auth
                )

    def test_explicit_dtype_is_carried_from_the_measured_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self.fixture(Path(tmp), dtype_policy="float16")
            self.assertEqual(frozen_backend_plan(*args)["cuda_dtype"], "float16")

    def test_exact_cache_release_still_requires_its_measured_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self.fixture(Path(tmp), "cuda_exact_cache.py")
            plan = frozen_backend_plan(*args)
            self.assertEqual(plan["entrypoint"], "scripts/cuda_exact_cache.py")
            (args[-1] / plan["entrypoint"]).write_text("# changed cache\n")
            with self.assertRaises(ValueError):
                frozen_backend_plan(*args)

    def test_source_notebook_and_gate_drift_block_preparation(self):
        for change in ("source", "notebook", "failed-gate", "smoke", "extra-file"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                notebook, deployment, run, report, package = self.fixture(Path(tmp))
                if change == "source":
                    (package / "scripts/cuda_cached.py").write_text("# drift\n")
                elif change == "notebook":
                    notebook.write_text(notebook.read_text() + "\n")
                elif change == "failed-gate":
                    report["gate"]["passed"] = False
                elif change == "smoke":
                    deployment["samples"] = 20
                else:
                    (package / "unexpected.py").write_text("# not measured\n")
                with self.assertRaises(ValueError):
                    frozen_backend_plan(notebook, deployment, run, report, package)

    def test_convolution_release_preserves_backend_and_requires_full_passed_gate(self):
        for change in (None, "source", "failed-gate", "smoke"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                args = self.fixture(Path(tmp), "cuda_fla_conv.py")
                _notebook, deployment, run, report, package = args
                if change is None:
                    plan = frozen_backend_plan(*args)
                    self.assertEqual(plan["entrypoint"], "scripts/cuda_fla_conv.py")
                    self.assertEqual(
                        plan["requirements"],
                        ["flash-linear-attention==0.6.0", "fla-core==0.6.0"],
                    )
                    continue
                if change == "source":
                    (package / "scripts/cuda_fla_conv.py").write_text("# drift\n")
                elif change == "failed-gate":
                    report["gate"]["passed"] = False
                else:
                    deployment["samples"] = run["samples"] = 20
                with self.assertRaises(ValueError):
                    frozen_backend_plan(*args)

    def test_smoke_requires_five_samples_and_identical_gpu_model_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, gate, report, _ = self.fixture(Path(tmp))
            smoke = copy.deepcopy(gate)
            smoke["samples"] = 5
            summary = {
                "samples": 5,
                "execution_errors": 0,
                "uncertain_tool_calls": 0,
                "validation": {"unknown_state_hashes": 0},
                "watchdog_seconds": 30,
                "timeouts": 1,
            }
            self.assertEqual(
                validate_public_smoke(summary, smoke, gate, report),
                "PASS_WITH_TIMEOUT_WARNINGS",
            )
            for change in ("count", "gpu", "model", "source", "watchdog", "error"):
                candidate, metrics = copy.deepcopy(smoke), copy.deepcopy(summary)
                if change == "count":
                    candidate["samples"] = 2
                elif change == "gpu":
                    candidate["config"]["device"]["gpu"] = "other"
                elif change == "model":
                    candidate["models"]["llm"] = "different"
                elif change == "source":
                    candidate["source_sha256"] = {}
                elif change == "watchdog":
                    metrics["watchdog_seconds"] = 31
                else:
                    metrics["execution_errors"] = 1
                with self.subTest(change=change), self.assertRaises(ValueError):
                    validate_public_smoke(metrics, candidate, gate, report)

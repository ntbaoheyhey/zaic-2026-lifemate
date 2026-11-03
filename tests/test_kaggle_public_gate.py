import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from kaggle_public_gate import frozen_backend_plan, validate_public_smoke


class PublicGateTests(unittest.TestCase):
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
            "gate": {"passed": True, "reasons": []},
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

import contextlib
import copy
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import test_retrieval_public_gate as retrieval_fixtures

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_release_entrypoint import structural_smoke, verify_runtime
from prepare_cuda_release import dockerfile, prepare, runtime_constraints
from retrieval_public_gate import fingerprint


class CudaReleaseTests(unittest.TestCase):
    def test_retrieval_release_requires_promoted_arm_and_exact_offline_package(self):
        for change in (None, "unpromoted", "package", "dtype", "runtime"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                gate = root / "gate"
                gate.mkdir()
                notebook, record, run, report, package = retrieval_fixtures.fixture(
                    gate
                )
                (gate / "payload").mkdir()
                package.rename(gate / "payload/package")
                package = gate / "payload/package"
                (gate / "kernel").mkdir()
                notebook.rename(gate / "kernel/notebook.ipynb")
                sealed = root / "sealed"
                shutil.copytree(package, sealed)
                meta = json.loads((sealed / "package.json").read_text())
                meta["requires_model_download"] = False
                (sealed / "package.json").write_text(json.dumps(meta))
                report["package_sha256"] = run["config"]["package_sha256"] = (
                    hashlib.sha256((sealed / "package.json").read_bytes()).hexdigest()
                )
                run["config"]["device"].update(
                    dtype="float16",
                    torch_version="2.11.0+cu130",
                    packages={"numpy": "2.1.3"},
                )
                if change == "dtype":
                    run["config"]["device"]["dtype_policy"] = "auto"
                report["runtime"] = copy.deepcopy(run["config"]["device"])
                report["gate_run_fingerprint"] = fingerprint(run)
                control = copy.deepcopy(run)
                control["finished_at"] = "control-complete"
                report["retrieval"]["control_run_fingerprint"] = fingerprint(control)
                report["gate"]["reference_run_fingerprint"] = fingerprint(control)
                score = retrieval_fixtures.write_results(gate, record, run, report)
                (gate / "results/paired-retrieval-requirements.txt").write_text(
                    "torch==2.11.0+cu130\nnumpy==2.1.3\nhuggingface-hub==1.10.1\n"
                    "flash-linear-attention==0.6.0\nfla-core==0.6.0\n"
                    if change != "runtime"
                    else "numpy==2.4.6\n"
                )
                best = {**record["best_snapshot"], "id": "synthetic-retained"}
                if change != "unpromoted":
                    best["retrieval"] = {
                        "arm": retrieval_fixtures.ARM,
                        "reference_job": record["id"],
                        "gate_run_fingerprint": report["gate_run_fingerprint"],
                    }
                (root / "outputs").mkdir()
                (root / "outputs/BEST.json").write_text(json.dumps(best))
                if change == "package":
                    (sealed / "package.json").write_text("{}")
                with (
                    contextlib.chdir(root),
                    patch("prepare_cuda_release.verify_package", return_value=meta),
                ):
                    args = (
                        gate,
                        None,
                        sealed,
                        "synthetic/runtime@sha256:" + "a" * 64,
                        Path("outputs/release/synthetic"),
                    )
                    kwargs = {
                        "retrieval_score": score,
                        "retrieval_arm": retrieval_fixtures.ARM,
                    }
                    if change is None:
                        released = prepare(*args, **kwargs)
                        self.assertEqual(
                            released["backend"]["retrieval_arm"], retrieval_fixtures.ARM
                        )
                        self.assertFalse(released["gpu_docker_gate_passed"])
                        self.assertEqual(
                            released["package_sha256"], report["package_sha256"]
                        )
                    else:
                        with self.assertRaises(ValueError):
                            prepare(*args, **kwargs)
                        self.assertFalse(args[-1].exists())

    def test_dependency_constraints_use_verified_freeze_without_local_urls(self):
        runtime = {"torch_version": "2.11.0+cu130", "packages": {"numpy": "2.1.3"}}
        freeze = (
            "torch==2.11.0+cu130\nnumpy==2.1.3\nhuggingface_hub==1.10.1\n"
            "flash_linear_attention==0.6.0\nfla-core==0.6.0\nsafetensors==0.8.0\n"
            "local-only @ file:///private/build"
        )
        result = runtime_constraints(freeze, runtime)
        self.assertIn("safetensors==0.8.0", result)
        self.assertIn("huggingface-hub==1.10.1", result)
        self.assertNotIn("file:", result)
        with self.assertRaises(ValueError):
            runtime_constraints(freeze.replace("numpy==2.1.3", "numpy==2.4.6"), runtime)

    def test_runtime_rejects_python_torch_dependency_drift_and_cpu_inference(self):
        cuda = SimpleNamespace(
            is_available=Mock(return_value=False), device_count=Mock(return_value=0)
        )
        torch = SimpleNamespace(
            __version__="2.11.0+cu130",
            version=SimpleNamespace(cuda="13.0"),
            cuda=cuda,
        )
        expected = {
            "python_version": sys.version.split()[0],
            "torch_version": torch.__version__,
            "cuda_version": "13.0",
            "packages": {"transformers": "5.13.0"},
        }
        with (
            patch.dict(sys.modules, {"torch": torch}),
            patch("importlib.metadata.version", return_value="5.13.0"),
        ):
            self.assertEqual(verify_runtime(expected, structural=True), expected)
            with self.assertRaisesRegex(ValueError, "one CUDA"):
                verify_runtime(expected)
            cuda.is_available.return_value = True
            cuda.device_count.return_value = 1
            self.assertEqual(verify_runtime(expected), expected)
            for key in ("python_version", "torch_version", "cuda_version", "packages"):
                changed = copy.deepcopy(expected)
                changed[key] = (
                    {"transformers": "different"} if key == "packages" else "different"
                )
                with self.subTest(key=key), self.assertRaises(ValueError):
                    verify_runtime(changed)

    def test_docker_uses_digest_offline_runtime_and_never_installs_unpinned_torch(self):
        runtime = {"packages": {"transformers": "5.13.0", "numpy": "2.1.3"}}
        image = "pytorch/pytorch:2.11.0-cuda13.0-cudnn9-runtime@sha256:" + "a" * 64
        result = dockerfile(image, runtime)
        self.assertIn("FROM --platform=linux/amd64 " + image, result)
        self.assertIn("HF_HUB_OFFLINE=1", result)
        self.assertIn("LIFEMATE_DATA_ROOT=/data", result)
        self.assertIn("ln -s /result result", result)
        self.assertIn("transformers==5.13.0", result)
        self.assertIn("verify_runtime", result)
        self.assertNotIn("torch==", result)
        for bad in ("pytorch/pytorch:latest", image + "\nRUN false"):
            with self.assertRaises(ValueError):
                dockerfile(bad, runtime)

    def test_structural_smoke_reads_two_rows_without_model_or_prediction(self):
        rows = [{"id": "synthetic-a"}, {"id": "synthetic-b"}]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            input_file = root / "public_test.jsonl"
            input_file.write_text("".join(json.dumps(r) + "\n" for r in rows))
            layout = {"input": input_file, "split": "public_test"}
            with (
                patch("submission_entrypoint.verify_package", return_value={}),
                patch("submission_entrypoint.input_layout", return_value=layout),
                patch("submission_entrypoint.runtime_root", return_value=root),
                patch("lifemate.asr.audio_references", return_value=["audio.wav"]),
                patch("lifemate.asr.audio_path") as paths,
            ):
                result = structural_smoke(root, root)
                self.assertEqual(result["samples"], 2)
                self.assertFalse(result["model_loaded"])
                self.assertFalse(result["predictions_written"])
                self.assertEqual(paths.call_count, 2)
                rows[0]["label"] = []
                input_file.write_text("".join(json.dumps(r) + "\n" for r in rows))
                with self.assertRaisesRegex(ValueError, "supervision"):
                    structural_smoke(root, root)

    def test_matching_python_stage_pins_the_exact_cuda_torch_wheel(self):
        runtime = {
            "torch_version": "2.11.0+cu130",
            "packages": {"transformers": "5.13.0"},
        }
        base = "nvidia/cuda:13.0.2-cudnn-runtime-ubuntu24.04@sha256:" + "a" * 64
        python = "python:3.13.16-slim-bookworm@sha256:" + "b" * 64
        result = dockerfile(base, runtime, python)
        self.assertIn("AS python-runtime", result)
        self.assertIn("COPY --from=python-runtime", result)
        self.assertIn("torch==2.11.0+cu130", result)
        self.assertIn("https://download.pytorch.org/whl/cu130", result)
        self.assertIn("--extra-index-url https://pypi.org/simple", result)
        with self.assertRaises(ValueError):
            dockerfile(base, runtime, "python:latest")
        with self.assertRaises(ValueError):
            dockerfile(base, {**runtime, "torch_version": "arbitrary"}, python)

    def test_release_refuses_auto_dtype_even_if_t4_reported_float16(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            gate = root / "gate"
            (gate / "results").mkdir(parents=True)
            (gate / "run.json").write_text(
                json.dumps({"id": "synthetic", "best_snapshot": {"id": "BEST"}})
            )
            (gate / "results/b1-fla.run.json").write_text(
                json.dumps({"config": {"device": {"dtype": "float16"}}})
            )
            original = Path.read_text

            def read(path, *args, **kwargs):
                if str(path) == "outputs/BEST.json":
                    return json.dumps({"id": "BEST"})
                return original(path, *args, **kwargs)

            with (
                patch.object(Path, "read_text", read),
                self.assertRaisesRegex(ValueError, "explicitly fixed FP16"),
            ):
                prepare(
                    gate,
                    {"runs": [{"id": "synthetic"}]},
                    root,
                    "unused",
                    root / "out",
                )


if __name__ == "__main__":
    unittest.main()

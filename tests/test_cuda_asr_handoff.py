import contextlib
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_cuda_audio
from cuda_asr_handoff import (
    asr_binding,
    audit_asr_handoff,
    verify_asr_evidence,
    verify_staged_asr,
)
from cuda_latency import digest


class CudaAsrHandoffTests(unittest.TestCase):
    def fixture(self):
        path = Path("models/asr")
        path.mkdir(parents=True)
        record, pin = test_cuda_audio.CudaAudioTests().merged_fixture(path, asr=True)
        record["selected_checkpoint"] = "checkpoint-1"
        (path / "run.json").write_text(json.dumps(record))
        asr = {
            "model_key": "qwen3-asr",
            "precision": "8bit",
            "context": "none",
            "postprocess": "none",
            "language": "Vietnamese",
            "max_tokens": 256,
            "model_path": "models/mlx",
            "fp16_model_path": str(path),
            "fine_tuned": True,
            "base_model": pin["repo_id"],
            "base_revision": pin["revision"],
            "training_run": "train-1",
            "selected_checkpoint": record["selected_checkpoint"],
            "model_sha256": "selected-mlx-hash",
            "handoff_id": "asr-1",
        }
        model = {
            "id": asr["handoff_id"],
            "kind": "asr",
            "mlx_8bit": asr["model_path"],
            "fp16_merged": asr["fp16_model_path"],
            "base_model": asr["base_model"],
            "base_revision": asr["base_revision"],
            "train_run": asr["training_run"],
            "selected_checkpoint": asr["selected_checkpoint"],
            "asr_parameters": record["base_parameters"],
            "sha256": {
                "mlx_8bit": {"model.safetensors": asr["model_sha256"]},
                "fp16_run": digest(path / "run.json"),
                "fp16_merged": record["files_sha256"],
            },
        }
        best = {"asr": asr}
        handoff = {"models": [model]}
        package = {"asr": pin, "asr_directory": str(path)}
        registry = {"qwen3-asr": {"license": "Apache-2.0"}}
        spec = audit_asr_handoff(best, handoff, package, registry)
        package["merged_checkpoints"] = {"asr": spec}
        return best, handoff, package, registry

    def test_selected_export_is_checked_without_loading_a_model(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            best, _, package, _ = self.fixture()
            model = verify_staged_asr(Path.cwd(), package)
            self.assertEqual(model["tensor_elements_conservative"], 4)
            verify_asr_evidence(best, package, model)
            (Path("models/asr") / "config.json").write_text('{"changed":true}')
            with self.assertRaisesRegex(ValueError, "bytes differ"):
                verify_staged_asr(Path.cwd(), package)

    def test_best_and_handoff_must_select_identical_checkpoint_and_conversion(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            best, handoff, package, registry = self.fixture()
            for key in (
                "selected_checkpoint",
                "training_run",
                "model_sha256",
                "base_revision",
            ):
                altered = copy.deepcopy(best)
                altered["asr"][key] = "other"
                with self.subTest(key=key), self.assertRaises(ValueError):
                    audit_asr_handoff(altered, handoff, package, registry)
            changed = copy.deepcopy(handoff)
            changed["models"][0]["sha256"]["fp16_run"] = "changed"
            with self.assertRaises(ValueError):
                audit_asr_handoff(best, changed, package, registry)

    def test_base_fallback_or_changed_cuda_weights_cannot_pass_the_gate(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            best, _, package, _ = self.fixture()
            model = verify_staged_asr(Path.cwd(), package)
            for change in (
                {"conversion": "original-ASR-to-native-Transformers-v1"},
                {"conversion": {}},
            ):
                changed = copy.deepcopy(model)
                changed["manifest"].update(change)
                with self.subTest(change=change), self.assertRaises(ValueError):
                    verify_asr_evidence(best, package, changed)
            model["files_sha256"]["model.safetensors"] = "wrong"
            with self.assertRaises(ValueError):
                verify_asr_evidence(best, package, model)
            base = {"asr": {"model_key": "qwen3-asr"}}
            with self.assertRaises(ValueError):
                asr_binding(base, package)
            with self.assertRaises(ValueError):
                asr_binding(
                    best,
                    {k: v for k, v in package.items() if k != "merged_checkpoints"},
                )

    def test_materializer_downloads_only_the_base_llm_and_preserves_merged_asr(self):
        import materialize_cuda_package

        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            _, _, package, _ = self.fixture()
            original_asr_hash = digest("models/asr/model.safetensors")
            package.update(
                requires_model_download=True,
                model_key="qwen3.5-4b",
                model_directory="models/llm",
                model={"repo_id": "synthetic/llm", "revision": "pinned"},
            )
            registry = {
                "qwen3.5-4b": {
                    "base_model": "synthetic/llm",
                    "base_revision": "pinned",
                },
                "qwen3-asr": {
                    "base_model": package["asr"]["repo_id"],
                    "base_revision": "pinned",
                },
            }
            Path("configs").mkdir()
            Path("configs/models.json").write_text(json.dumps(registry))
            package["files_sha256"] = {
                str(p): digest(p) for p in Path(".").rglob("*") if p.is_file()
            }
            Path("package.json").write_text(json.dumps(package))

            def download(repo, **kwargs):
                self.assertEqual(repo, "synthetic/llm")
                target = kwargs["local_dir"]
                target.mkdir(parents=True)
                (target / "config.json").write_text("{}")

            api = Mock()
            hub = SimpleNamespace(
                HfApi=Mock(return_value=api),
                snapshot_download=Mock(side_effect=download),
            )
            with (
                patch.dict(sys.modules, {"huggingface_hub": hub}),
                patch.object(
                    sys, "argv", ["materialize", "--package", ".", "--cache", "cache"]
                ),
                patch.object(
                    materialize_cuda_package,
                    "verify_snapshot",
                    return_value={"files_sha256": {}},
                ),
                patch.object(materialize_cuda_package, "convert") as convert,
                patch("submission_entrypoint.verify_package"),
            ):
                materialize_cuda_package.main()
            convert.assert_not_called()
            self.assertEqual(hub.snapshot_download.call_count, 1)
            self.assertEqual(digest("models/asr/model.safetensors"), original_asr_hash)
            self.assertFalse(
                json.loads(Path("package.json").read_text())["requires_model_download"]
            )

import contextlib
import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import materialize_cuda_package
import test_cuda_asr_handoff
import test_cuda_audio
from cuda_asr_handoff import asr_binding
from cuda_latency import digest
from cuda_llm_handoff import (
    export_binding,
    llm_binding,
    verify_llm_evidence,
    verify_staged_llm,
)
from stage_kaggle_llm import locate_export, stage, staged_manifest


class CudaLlmHandoffTests(unittest.TestCase):
    def fixture(self):
        best, _, package, registry = (
            test_cuda_asr_handoff.CudaAsrHandoffTests().fixture()
        )
        root = Path("models/llm")
        root.mkdir()
        record, pin = test_cuda_audio.CudaAudioTests().merged_fixture(root, asr=False)
        (root / "LICENSE").write_text("Synthetic Apache-2.0 license fixture")
        record.update(
            platform="kaggle",
            dtype="torch.float16",
            checkpoint="checkpoint-000200",
            training_run_sha256="1" * 64,
        )
        record["files_sha256"]["LICENSE"] = digest(root / "LICENSE")
        (root / "run.json").write_text(json.dumps(record))
        (root / "download-manifest.json").write_text(
            json.dumps({**pin, "conversion": record})
        )
        package.update(model_key="qwen3.5-4b", model_directory="models/llm", model=pin)
        registry["qwen3.5-4b"] = {
            "base_model": pin["repo_id"],
            "base_revision": pin["revision"],
            "base_parameter_count": pin["base_parameter_count"],
            "license": "Apache-2.0",
        }
        best["llm"] = {
            "model_key": "qwen3.5-4b",
            "precision": "float16",
            "adapter": None,
            "fine_tuned": True,
            "base_model": pin["repo_id"],
            "base_revision": pin["revision"],
            "training_run": "synthetic-main",
            "training_run_sha256": record["training_run_sha256"],
            "selected_checkpoint": record["checkpoint"],
            "handoff_id": "synthetic-main-ft",
            "export_run_sha256": digest(root / "run.json"),
        }
        package["merged_checkpoints"]["model"] = export_binding(
            best, package, record, digest(root / "download-manifest.json")
        )
        return best, package, registry

    def test_selected_main_and_asr_exports_coexist_without_model_loading(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            best, package, _ = self.fixture()
            model = verify_staged_llm(Path.cwd(), package)
            self.assertEqual(model["tensor_elements_conservative"], 4)
            verify_llm_evidence(best, package, model)
            self.assertIsNotNone(asr_binding(best, package))
            self.assertIsNone(
                asr_binding(
                    {"asr": {}},
                    {
                        **package,
                        "merged_checkpoints": {
                            "model": package["merged_checkpoints"]["model"]
                        },
                    },
                )
            )
            (Path("models/llm") / "model.safetensors").write_bytes(b"wrong main")
            with self.assertRaisesRegex(ValueError, "bytes differ"):
                verify_staged_llm(Path.cwd(), package)

    def test_base_fallback_wrong_checkpoint_and_runtime_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            best, package, _ = self.fixture()
            model = verify_staged_llm(Path.cwd(), package)
            for key, value in (
                ("checkpoint", "checkpoint-000307"),
                ("training_run_sha256", "2" * 64),
                ("platform", "mac"),
                ("dtype", "bfloat16"),
                ("merged_layers_verified", 2),
                ("saved_tensor_elements", 5),
            ):
                altered = copy.deepcopy(model)
                altered["manifest"]["conversion"][key] = value
                with self.subTest(key=key), self.assertRaises(ValueError):
                    verify_llm_evidence(best, package, altered)
            base = {**model, "manifest": {"conversion": None}}
            with self.assertRaises(ValueError):
                verify_llm_evidence(best, package, base)
            base_best = {"llm": {"model_key": "qwen3.5-4b", "adapter": None}}
            base_package = {**package, "merged_checkpoints": {}}
            with self.assertRaisesRegex(ValueError, "Undeclared"):
                verify_llm_evidence(base_best, base_package, model)

    def test_binding_rejects_unpinned_files_paths_and_parameter_budget(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            best, package, _ = self.fixture()
            for change in (
                {"parameters": 5_000_000_000},
                {"export_run_sha256": "2" * 64},
                {"download_manifest_sha256": "not-a-hash"},
                {"files_sha256": {"../escape": "2" * 64, "LICENSE": "2" * 64}},
                {"directory": "../outside"},
            ):
                altered = copy.deepcopy(package)
                altered["merged_checkpoints"]["model"].update(change)
                with self.subTest(change=change), self.assertRaises(ValueError):
                    llm_binding(best, altered)

    def test_materializer_keeps_both_exports_and_never_downloads_base_weights(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            _, package, registry = self.fixture()
            package["requires_model_download"] = True
            Path("configs").mkdir()
            registry["qwen3-asr"].update(
                base_model=package["asr"]["repo_id"], base_revision="pinned"
            )
            Path("configs/models.json").write_text(json.dumps(registry))
            package["files_sha256"] = {
                str(p): digest(p) for p in Path(".").rglob("*") if p.is_file()
            }
            Path("package.json").write_text(json.dumps(package))
            before = {
                str(p): digest(p) for p in Path("models").rglob("*") if p.is_file()
            }
            hub = SimpleNamespace(HfApi=Mock(), snapshot_download=Mock())
            with (
                patch.dict(sys.modules, {"huggingface_hub": hub}),
                patch.object(
                    sys, "argv", ["materialize", "--package", ".", "--cache", "cache"]
                ),
                patch.object(materialize_cuda_package, "convert") as convert,
                patch("submission_entrypoint.verify_package"),
            ):
                materialize_cuda_package.main()
            hub.snapshot_download.assert_not_called()
            hub.HfApi.assert_not_called()
            convert.assert_not_called()
            self.assertEqual(
                before,
                {str(p): digest(p) for p in Path("models").rglob("*") if p.is_file()},
            )
            self.assertFalse(
                json.loads(Path("package.json").read_text())["requires_model_download"]
            )

    def test_private_mount_is_staged_once_with_exact_hashes_and_no_network(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            tempfile.TemporaryDirectory() as private,
            contextlib.chdir(tmp),
        ):
            _, package, registry = self.fixture()
            source = Path(private) / "merged-llm-fp16"
            shutil.move("models/llm", source)
            package.update(requires_model_download=True, config={})
            registry["qwen3-asr"].update(
                base_model=package["asr"]["repo_id"],
                base_revision=package["asr"]["revision"],
                base_parameter_count=package["asr"]["base_parameter_count"],
            )
            Path("configs").mkdir()
            Path("configs/models.json").write_text(json.dumps(registry))
            package["files_sha256"] = {
                str(p): digest(p)
                for directory in (Path("configs"), Path("models"))
                for p in directory.rglob("*")
                if p.is_file()
            }
            Path("package.json").write_text(json.dumps(package))
            expected = staged_manifest(package)
            before = (source / "run.json").read_bytes()
            with patch("stage_kaggle_llm.os.link", side_effect=OSError("cross-device")):
                outcome = stage(Path.cwd(), Path(private))
            self.assertFalse(outcome["model_loaded"])
            self.assertEqual(json.loads(Path("package.json").read_text()), expected)
            self.assertEqual((source / "run.json").read_bytes(), before)
            with self.assertRaisesRegex(ValueError, "already declares"):
                stage(Path.cwd(), Path(private))

    def test_missing_and_ambiguous_private_exports_cannot_be_selected(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            _, package, _ = self.fixture()
            spec = package["merged_checkpoints"]["model"]
            Path("private-input").mkdir()
            with self.assertRaisesRegex(ValueError, "exactly one"):
                locate_export("private-input", spec)
            shutil.copytree("models/llm", "private-input/a")
            shutil.copytree("models/llm", "private-input/b")
            with self.assertRaisesRegex(ValueError, "exactly one"):
                locate_export("private-input", spec)

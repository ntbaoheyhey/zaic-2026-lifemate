import ast
import contextlib
import copy
import json
import runpy
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_cuda_llm_handoff

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_latency import digest
from prepare_merged_llm_audio import epoch_audio_source, prepare


class PrepareMergedLlmAudioTests(unittest.TestCase):
    def test_main_uses_private_kernel_weights_and_preserves_inference_source(self):
        self.check_preparation(epoch=False)

    def test_epoch_builder_ships_compatible_verifier_and_original_inference(self):
        self.check_preparation(epoch=True)

    def check_preparation(self, *, epoch):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            best, package, registry = (
                test_cuda_llm_handoff.CudaLlmHandoffTests().fixture(epoch=epoch)
            )
            best.update(
                id="synthetic-main",
                commit="pushed-source",
                flags=[],
                inference={},
                fewshot_bank="bank",
            )
            control = Path("control")
            original = control / "payload/package"
            original.mkdir(parents=True)
            export = Path("export-metadata")
            export.mkdir()
            for name in ("run.json", "download-manifest.json"):
                shutil.copy2(Path("models/llm") / name, export / name)
            shutil.copytree("models/asr", original / "models/asr")
            (original / "scripts").mkdir()
            (original / "scripts/inference.py").write_text("# immutable inference\n")
            if epoch:
                source = (repo / "scripts/cuda_audio.py").read_text()
                function = next(
                    node
                    for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef)
                    and node.name == "verify_merged_checkpoint"
                )
                lines = source.splitlines(True)
                lines[function.lineno - 1 : function.end_lineno] = [
                    "def verify_merged_checkpoint(path, expected, *, asr):\n",
                    '    raise ValueError("synthetic legacy export format")\n',
                ]
                (original / "scripts/cuda_audio.py").write_text("".join(lines))
            (original / "configs").mkdir()
            registry["qwen3-asr"].update(
                base_model=package["asr"]["repo_id"],
                base_revision="pinned",
                base_parameter_count=6,
            )
            (original / "configs/models.json").write_text(json.dumps(registry))
            package["merged_checkpoints"].pop("model")
            package.update(config={}, requires_model_download=True)
            package["files_sha256"] = {
                str(p.relative_to(original)): digest(p)
                for p in original.rglob("*")
                if p.is_file()
            }
            (original / "package.json").write_text(json.dumps(package))
            (control / "payload/setup").mkdir()
            (control / "payload/setup/cuda_asr_handoff.py").write_text(
                'raise RuntimeError("stale ASR-only setup verifier")\n'
            )
            (control / "kernel").mkdir()
            notebook = {
                "cells": [
                    {
                        "cell_type": "code",
                        "metadata": {"tags": ["lifemate-preflight"]},
                        "source": [
                            "WORK = Path.cwd()\n",
                            'prepared = prepare_input(INPUT, TEMP, "audio")\n',
                            "SAMPLES = 152\n",
                        ],
                    },
                    {
                        "cell_type": "code",
                        "metadata": {},
                        "source": [
                            'with (WORK / "setup.log").open("x") as log:\n',
                            "    pass\n",
                        ],
                    },
                ]
            }
            (control / "kernel/notebook.ipynb").write_text(json.dumps(notebook))
            (control / "kernel/kernel-metadata.json").write_text(
                json.dumps({"id": "private-owner/control", "is_private": True})
            )
            record = {
                "id": "control",
                "best_snapshot": copy.deepcopy(best),
                "notebook_sha256": digest(control / "kernel/notebook.ipynb"),
                "input_sha256": "input-pin",
                "bundle_sha256": "bundle-pin",
            }
            record["best_snapshot"]["llm"] = {
                "model_key": "qwen3.5-4b",
                "precision": "float16",
                "adapter": None,
            }
            (control / "run.json").write_text(json.dumps(record))
            Path("scripts").symlink_to(repo / "scripts", target_is_directory=True)
            prior = (original / "scripts/inference.py").read_bytes()
            source = {"ref": "private-owner/asr", "path": "merged-asr", "private": True}
            with patch(
                "prepare_merged_llm_audio.subprocess.check_output",
                return_value="pushed-source",
            ):
                result = prepare(
                    control,
                    export,
                    best,
                    "candidate",
                    "synthetic-main",
                    "private-owner/main",
                    source,
                )
            self.assertEqual(result["samples"], 20)
            self.assertFalse(result["llm_weights_downloaded_to_mac"])
            setup = runpy.run_path("candidate/payload/setup/cuda_asr_handoff.py")
            prepared_package = json.loads(
                Path("candidate/payload/package/package.json").read_text()
            )
            self.assertEqual(
                setup["asr_binding"](best, prepared_package),
                prepared_package["merged_checkpoints"]["asr"],
            )
            self.assertEqual(
                result["verification_only_refresh"],
                ["scripts/cuda_audio.py"] if epoch else [],
            )
            self.assertEqual(
                Path("candidate/payload/package/scripts/inference.py").read_bytes(),
                prior,
            )
            if epoch:
                updated = Path("candidate/payload/package/scripts/cuda_audio.py")
                epoch_package = json.loads(
                    Path("candidate/payload/package/package.json").read_text()
                )
                self.assertEqual(
                    updated.read_bytes(), (repo / "scripts/cuda_audio.py").read_bytes()
                )
                self.assertEqual(
                    epoch_package["files_sha256"]["scripts/cuda_audio.py"],
                    digest(updated),
                )
                self.assertNotEqual(
                    updated.read_bytes(),
                    (original / "scripts/cuda_audio.py").read_bytes(),
                )
            meta = json.loads(Path("candidate/kernel/kernel-metadata.json").read_text())
            self.assertTrue(meta["is_private"])
            self.assertEqual(
                meta["kernel_sources"], ["private-owner/asr", "private-owner/main"]
            )
            with tarfile.open("candidate/dataset/bundle.tar.gz") as archive:
                self.assertFalse(
                    any(x.name.endswith(".safetensors") for x in archive.getmembers())
                )
            generated = json.loads(Path("candidate/kernel/notebook.ipynb").read_text())
            for cell in generated["cells"]:
                compile("".join(cell["source"]), "notebook", "exec")
            self.assertIn(
                "stage_kaggle_llm.py", "".join(generated["cells"][1]["source"])
            )
            self.assertEqual((original / "scripts/inference.py").read_bytes(), prior)
            stale = json.loads((export / "download-manifest.json").read_text())
            stale["conversion"].pop("epoch" if epoch else "platform")
            (export / "download-manifest.json").write_text(json.dumps(stale))
            with self.assertRaisesRegex(ValueError, "same completed export"):
                prepare(
                    control,
                    export,
                    best,
                    "bad-candidate",
                    "synthetic-bad",
                    "private-owner/main",
                    source,
                )
            self.assertFalse(Path("bad-candidate").exists())

    def test_verifier_refresh_cannot_change_audio_execution_or_dtype(self):
        source = (
            Path(__file__).resolve().parents[1] / "scripts/cuda_audio.py"
        ).read_text()
        changed = source.replace(
            'precision=settings.get("cuda_dtype", "auto")', 'precision="bfloat16"'
        )
        self.assertNotEqual(source, changed)
        with self.assertRaisesRegex(ValueError, "frozen audio inference"):
            epoch_audio_source(source, changed)

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from kaggle_inputs import sha256_file
from plan_execute_exports import copy_asr_metadata, resolve_exports


class ExportAssemblyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.input = self.root / "input/kernels/owner"
        self.llm = self.input / "llm/merged-llm-fp16"
        self.source = self.input / "asr/asr-lora-result/merged-asr"
        self.package = self.root / "package"
        self.meta = self.package / "models/asr"
        self.bundle = self.root / "bundle"
        for path in (self.llm, self.source, self.meta, self.bundle):
            path.mkdir(parents=True)
        # Bytes are tiny test fixtures, never loadable model weights.
        self.spec = {}
        for name, path in (("llm", self.llm), ("asr", self.meta)):
            for filename in (
                "run.json",
                "config.json",
                "tokenizer.json",
                "model.safetensors",
            ):
                (path / filename).write_text(json.dumps({"fixture": name + filename}))
            self.spec[name] = {
                "directory": "models/asr",
                "export_run_sha256": sha256_file(path / "run.json"),
                "files_sha256": {
                    f.name: sha256_file(f)
                    for f in path.iterdir()
                    if f.name != "run.json"
                },
            }
        shutil.copyfile(
            self.meta / "model.safetensors", self.source / "model.safetensors"
        )
        (self.source.parent / "run.json").write_text('{"training":true}')
        (self.source / "config.json").write_text('{"different_training_config":true}')
        copy_asr_metadata(
            self.package, self.bundle / "model-metadata/asr", self.spec["asr"]
        )

    def resolve(self, bundle=None, work=None):
        return resolve_exports(
            self.root / "input",
            bundle or self.bundle,
            work or self.root / "work",
            self.spec,
        )

    def test_exact_metadata_with_training_weight_source_in_four_layouts(self):
        import tarfile

        for compressed in (False, True):
            for nested in (False, True):
                with self.subTest(compressed=compressed, nested=nested):
                    target = self.root / f"layout-{compressed}-{nested}"
                    payload = target / ("extra/payload" if nested else "payload")
                    if compressed:
                        archive = target.with_suffix(".tar.gz")
                        with tarfile.open(archive, "w:gz") as tar:
                            tar.add(self.bundle, arcname="payload")
                        with tarfile.open(archive) as tar:
                            tar.extractall(payload.parent, filter="data")
                    else:
                        shutil.copytree(self.bundle, payload)
                    llm, asr = self.resolve(payload, target / "work")
                    self.assertEqual(llm, self.llm)
                    self.assertEqual(
                        sha256_file(asr / "run.json"),
                        self.spec["asr"]["export_run_sha256"],
                    )
                    self.assertEqual(
                        sha256_file(asr / "config.json"),
                        self.spec["asr"]["files_sha256"]["config.json"],
                    )
                    self.assertTrue((asr / "model.safetensors").is_symlink())
                    self.assertFalse(
                        (payload / "model-metadata/asr/model.safetensors").exists()
                    )

    def test_missing_or_duplicate_weight_source_rejected(self):
        weight = self.source / "model.safetensors"
        weight.unlink()
        with self.assertRaisesRegex(ValueError, "ASR weight source; found 0"):
            self.resolve()
        shutil.copyfile(self.meta / "model.safetensors", weight)
        shutil.copytree(self.source.parent, self.input / "duplicate/asr-lora-result")
        with self.assertRaisesRegex(ValueError, "ASR weight source; found 2"):
            self.resolve()

    def test_corrupt_source_weights_rejected(self):
        (self.source / "model.safetensors").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "artifact mismatch: model.safetensors"):
            self.resolve()

    def test_corrupt_packaged_metadata_rejected(self):
        (self.bundle / "model-metadata/asr/tokenizer.json").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "artifact mismatch: tokenizer.json"):
            self.resolve()

    def test_missing_or_duplicate_llm_rejected(self):
        shutil.copytree(self.llm, self.input / "duplicate-llm")
        with self.assertRaisesRegex(ValueError, "LLM export; found 2"):
            self.resolve()
        spec = copy.deepcopy(self.spec)
        self.spec["llm"]["export_run_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "LLM export; found 0"):
            self.resolve()
        self.spec = spec

    def test_metadata_copy_rejects_changed_original_and_existing_output(self):
        with self.assertRaises(FileExistsError):
            copy_asr_metadata(
                self.package, self.bundle / "model-metadata/asr", self.spec["asr"]
            )
        (self.meta / "run.json").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "artifact mismatch: run.json"):
            copy_asr_metadata(self.package, self.root / "new-meta", self.spec["asr"])

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from seal_cuda_package import seal


def write_json(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


class SealCudaPackageTests(unittest.TestCase):
    def fixture(self, root):
        template = root / "template"
        template.mkdir()
        (template / "source.py").write_text("frozen source")
        source_hash = hashlib.sha256((template / "source.py").read_bytes()).hexdigest()
        original = {
            "requires_model_download": True,
            "files_sha256": {"source.py": source_hash},
            "model_directory": "models/llm",
            "asr_directory": "models/asr",
        }
        models = {}
        extra_files = {}
        for role, key in (("llm", "model"), ("asr", "asr")):
            directory = root / role
            directory.mkdir()
            (directory / "model.safetensors").write_bytes(role.encode())
            weight_hash = hashlib.sha256(role.encode()).hexdigest()
            pin = {"repo_id": "synthetic-" + role, "revision": "pinned"}
            original[key] = pin
            manifest = {**pin, "files_sha256": {"model.safetensors": weight_hash}}
            manifest_hash = write_json(directory / "download-manifest.json", manifest)
            files = {
                "model.safetensors": weight_hash,
                "download-manifest.json": manifest_hash,
            }
            models[role] = {"manifest": manifest, "files_sha256": files}
            extra_files.update(
                {f"models/{role}/{name}": h for name, h in files.items()}
            )
            # Local bookkeeping is not trusted or copied into the release.
            (directory / "download-manifest.json").write_text("older local metadata")
        template_hash = write_json(template / "package.json", original)
        package = {
            **original,
            "requires_model_download": False,
            "template_sha256": template_hash,
            "files_sha256": {**original["files_sha256"], **extra_files},
        }
        package_hash = write_json(root / "measured.json", package)
        run = {
            "status": "complete",
            "models": models,
            "source_sha256": package["files_sha256"],
            "config": {"package_sha256": package_hash},
        }
        write_json(root / "run.json", run)
        args = (
            template,
            root / "measured.json",
            root / "run.json",
            root / "llm",
            root / "asr",
            root / "output",
        )
        return original, package, run, args

    def test_reproduces_measured_manifest_and_every_byte_without_loading(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original, package, _, args = self.fixture(root)
            with patch(
                "seal_cuda_package.verify_package", side_effect=[original, package]
            ):
                result = seal(*args)
            self.assertFalse(result["model_loaded"])
            self.assertFalse(result["cuda_quality_claim"])
            for name, expected in package["files_sha256"].items():
                self.assertEqual(
                    hashlib.sha256((args[-1] / name).read_bytes()).hexdigest(), expected
                )
            self.assertEqual(
                (args[-1] / "package.json").read_bytes(), args[1].read_bytes()
            )
            self.assertEqual(
                (root / "llm/download-manifest.json").read_text(),
                "older local metadata",
            )

    def test_rejects_weight_drift_before_creating_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original, _, _, args = self.fixture(root)
            (root / "asr/model.safetensors").write_bytes(b"wrong weights")
            with (
                patch("seal_cuda_package.verify_package", return_value=original),
                self.assertRaisesRegex(ValueError, "checkpoint bytes"),
            ):
                seal(*args)
            self.assertFalse(args[-1].exists())

    def test_rejects_unreproducible_manifest_and_existing_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original, _, run, args = self.fixture(root)
            run["models"]["llm"]["manifest"]["unmeasured"] = True
            write_json(args[2], run)
            with (
                patch("seal_cuda_package.verify_package", return_value=original),
                self.assertRaisesRegex(ValueError, "manifest cannot"),
            ):
                seal(*args)
            self.assertFalse(args[-1].exists())
            args[-1].mkdir()
            with self.assertRaisesRegex(ValueError, "fresh output"):
                seal(*args)


if __name__ == "__main__":
    unittest.main()

"""Integrity checks for model-visible inputs after Kaggle payload cleanup."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from research_asr_context_mlx import verify_mlx_inputs


class MLXInputsTests(unittest.TestCase):
    def fixture(self, path):
        (path / "audio").mkdir()
        (path / "audio/x.wav").write_bytes(b"test audio")
        (path / "requests.json").write_text(json.dumps([{"audio": "audio/x.wav"}]))
        for name in ("config.json", "models.json"):
            (path / name).write_text("{}")
        files = {
            p.relative_to(path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in path.rglob("*")
            if p.is_file()
        }
        files["training-result/adapter/adapter_model.safetensors"] = "0" * 64
        (path / "research-manifest.json").write_text(
            json.dumps({"files_sha256": files})
        )

    def test_removed_unused_adapter_does_not_require_redownload(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            self.fixture(path)
            verify_mlx_inputs(path)

    def test_modified_audio_and_context_are_rejected(self):
        for relative in ("audio/x.wav", "requests.json"):
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as name:
                path = Path(name)
                self.fixture(path)
                if relative.endswith(".json"):
                    (path / relative).write_text(
                        json.dumps([{"audio": "audio/x.wav", "entities": ["new"]}])
                    )
                else:
                    (path / relative).write_bytes(b"changed audio")
                with self.assertRaisesRegex(ValueError, "hash differs"):
                    verify_mlx_inputs(path)


if __name__ == "__main__":
    unittest.main()

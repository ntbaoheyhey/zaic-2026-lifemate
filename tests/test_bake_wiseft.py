"""Offline export must preserve the measured interpolation and source identities."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bake_wiseft import bake, sha


class BakeWiseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import torch
        except ImportError as error:
            raise unittest.SkipTest("PyTorch is optional in the CPU suite") from error
        if not hasattr(torch, "tensor"):
            raise unittest.SkipTest("PyTorch is absent from this environment")

    def fixture(self, root):
        import torch
        from safetensors.torch import save_file

        for folder in ("base", "main"):
            (root / folder).mkdir()
        rng = torch.Generator().manual_seed(2026)
        original = {
            "matrix": (torch.randn(17, 29, generator=rng) * 40).to(torch.bfloat16),
            "scalar": torch.tensor(1.25, dtype=torch.bfloat16),
        }
        fitted = {
            "matrix": (torch.randn(17, 29, generator=rng) * 40).half(),
            "scalar": torch.tensor(-0.75, dtype=torch.float16),
        }
        save_file(original, root / "base/weights.safetensors")
        save_file(fitted, root / "main/weights.safetensors")
        spec = {
            "alpha": 0.35,
            "base_sha256": {
                "weights.safetensors": sha(root / "base/weights.safetensors")
            },
            "main_sha256": {
                "weights.safetensors": sha(root / "main/weights.safetensors")
            },
        }
        return original, fitted, spec

    def test_every_output_bit_matches_measured_arithmetic_and_chunks_are_bounded(self):
        import torch
        from safetensors.torch import load_file
        from wiseft_audio import interpolate

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            original, fitted, spec = self.fixture(root)
            sizes = []

            def observe(base, main, second, coefficients):
                sizes.append(main.numel())
                return interpolate(base, main, second, coefficients)

            with patch("wiseft_audio.interpolate", side_effect=observe):
                report = bake(
                    root / "base",
                    root / "main",
                    root / "out.safetensors",
                    spec,
                    chunk_elements=13,
                    minimum_free_gib=0,
                )
            actual = load_file(root / "out.safetensors")
            self.assertLessEqual(max(sizes), 13)
            for name in fitted:
                expected = interpolate(
                    original[name].half(), fitted[name], None, (0.35, 0)
                )
                self.assertTrue(
                    torch.equal(
                        actual[name].view(torch.int16), expected.view(torch.int16)
                    )
                )
            self.assertEqual(report["sha256"], sha(root / "out.safetensors"))
            self.assertEqual(
                json.loads((root / "out.bake.json").read_text())["parameters"], 494
            )
            with self.assertRaisesRegex(ValueError, "Never overwrite"):
                bake(root / "base", root / "main", root / "out.safetensors", spec)

    def test_wrong_source_hash_and_disk_floor_fail_without_output(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _, _, spec = self.fixture(root)
            spec["main_sha256"]["weights.safetensors"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                bake(root / "base", root / "main", root / "out.safetensors", spec)
            self.assertFalse((root / "out.safetensors.partial").exists())
            spec["main_sha256"]["weights.safetensors"] = sha(
                root / "main/weights.safetensors"
            )
            with patch("bake_wiseft.shutil.disk_usage") as usage:
                usage.return_value.free = 0
                with self.assertRaisesRegex(ValueError, "disk floor"):
                    bake(root / "base", root / "main", root / "out.safetensors", spec)
            self.assertFalse((root / "out.safetensors.partial").exists())

    def test_nonfinite_weight_cannot_be_published(self):
        import torch
        from safetensors.torch import save_file

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _, fitted, spec = self.fixture(root)
            fitted["scalar"] = torch.tensor(float("nan"), dtype=torch.float16)
            save_file(fitted, root / "main/weights.safetensors")
            spec["main_sha256"]["weights.safetensors"] = sha(
                root / "main/weights.safetensors"
            )
            with self.assertRaisesRegex(ValueError, "Nonfinite"):
                bake(
                    root / "base",
                    root / "main",
                    root / "out.safetensors",
                    spec,
                    minimum_free_gib=0,
                )
            self.assertFalse((root / "out.safetensors").exists())


if __name__ == "__main__":
    unittest.main()

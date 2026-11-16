import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_fewshot
from prepare_submission_package import best_config, copy_checkpoint, portable_bank
from submission_runtime import CudaSubmissionSample


class SubmissionPackageTests(unittest.TestCase):
    def test_best_inference_limits_survive_packaging_and_keep_hard_watchdog(self):
        best = {
            "controller": "native",
            "flags": ["--min-generation-seconds", "3"],
            "inference": {
                "timeout": 30,
                "max_steps": 6,
                "max_tokens": 128,
                "context_limit": 8192,
            },
        }
        config, _ = best_config(best)
        for key, value in best["inference"].items():
            self.assertEqual(config[key], value)
        self.assertEqual(config["min_generation_seconds"], 3)
        for change in ({"timeout": 60}, {"max_tokens": 8192}, {"unknown": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                best_config({**best, "inference": {**best["inference"], **change}})

    def test_working_best_flags_are_preserved_and_unknown_flags_fail_closed(self):
        config, bank = best_config(
            {"controller": "native", "flags": ["--block-repeated-calls"]}
        )
        self.assertTrue(config["block_repeated_calls"])
        self.assertFalse(config["normalize_arguments"])
        self.assertEqual(config["timeout"], 30)
        self.assertIsNone(bank)
        with self.assertRaises(ValueError):
            best_config({"controller": "native", "flags": ["--unpackaged-option"]})
        with self.assertRaises(ValueError):
            best_config({"controller": "baseline", "flags": ["--fewshot-bank", "bank"]})

    def test_portable_bank_retains_examples_but_excludes_heldout_membership(self):
        fixture = test_fewshot.FewShotTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        output = fixture.root / "package"
        output.mkdir()
        original_bytes = (fixture.root / "examples.jsonl").read_bytes()
        result = portable_bank(fixture.root, fixture.original, output)
        membership = json.loads((output / result["original_manifest"]).read_text())
        self.assertEqual(set(membership["partitions"]), {"train"})
        self.assertNotIn("dev", membership["partitions"]["train"])
        self.assertEqual(
            (output / result["directory"] / "examples.jsonl").read_bytes(),
            original_bytes,
        )
        self.assertEqual(
            result["source_pin"]["examples_sha256"],
            result["runtime_pin"]["examples_sha256"],
        )
        config, bank = best_config(
            {
                "controller": "native",
                "flags": ["--fewshot-bank", "bank", "--fewshot-token-budget", "2048"],
            }
        )
        self.assertEqual(bank, Path("bank"))
        self.assertEqual(config["fewshot_token_budget"], 2048)

    def test_cuda_factory_receives_verified_portable_demonstrations(self):
        fixture = test_fewshot.FewShotTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        output = fixture.root / "package"
        output.mkdir()
        descriptor = portable_bank(fixture.root, fixture.original, output)
        fake_torch = SimpleNamespace(
            manual_seed=Mock(),
            cuda=SimpleNamespace(
                manual_seed_all=Mock(),
                synchronize=Mock(),
                reset_peak_memory_stats=Mock(),
            ),
            backends=SimpleNamespace(cudnn=SimpleNamespace(benchmark=True)),
        )
        parameter = SimpleNamespace(
            device=SimpleNamespace(type="cuda"), numel=lambda: 100
        )
        backend = SimpleNamespace(
            model=SimpleNamespace(parameters=lambda: [parameter]),
            start_sample=Mock(),
        )
        reset_cache = backend.start_sample
        settings = {
            "root": "unused",
            "model": "unused",
            "split": "private_test",
            "config": {
                "controller": "native",
                "context_limit": 16384,
                "fewshot_token_budget": 2048,
            },
            "fewshot": {
                "directory": str(output / descriptor["directory"]),
                "original_manifest": str(output / descriptor["original_manifest"]),
            },
        }
        with (
            patch.dict(sys.modules, {"torch": fake_torch}),
            patch("lifemate.backends.TransformersBackend", return_value=backend),
            patch("lifemate.data.tools_from_catalog", return_value={}),
            patch("lifemate.data.load_runtime", return_value=object()),
        ):
            sample = CudaSubmissionSample(settings)
            sample.backend.start_sample()
        reset_cache.assert_called_once_with()
        fake_torch.cuda.reset_peak_memory_stats.assert_called_once_with()
        self.assertEqual(sample.config["fewshot_bank"].pin, descriptor["runtime_pin"])
        self.assertNotIn("fewshot_bank", settings["config"])
        self.assertEqual(sample.split, "private_test")
        fake_torch.manual_seed.assert_called_once_with(2026)
        fake_torch.cuda.manual_seed_all.assert_called_once_with(2026)

    def test_checkpoint_copy_excludes_cache_and_unrelated_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "source", Path(tmp) / "target"
            source.mkdir()
            (source / "config.json").write_text("{}")
            (source / "run.json").write_text('{"status":"export-complete"}')
            (source / "model.safetensors").write_bytes(b"synthetic weights")
            (source / "auth.json").write_text(json.dumps({"private": "not packaged"}))
            (source / ".cache").mkdir()
            (source / ".cache/private").write_text("not packaged")
            copy_checkpoint(source, target)
            self.assertEqual(
                {p.name for p in target.iterdir()},
                {"config.json", "model.safetensors", "run.json"},
            )
            (target / "config.json").write_text('{"changed":true}')
            self.assertEqual((source / "config.json").read_text(), "{}")


if __name__ == "__main__":
    unittest.main()

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cuda_latency import digest
from r2_adapter_audio import (
    R2WatchdogFactory,
    config_digest,
    main,
    mix_merged,
    validate_adapter,
    verify_source,
)
from test_v19_train_core import fixture


class R2SourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.training = self.root / "training"
        self.base = self.root / "base"
        self.training.mkdir()
        self.base.mkdir()
        self.checkpoint = self.training / "checkpoint-000001-000001"
        self.checkpoint.mkdir()
        _, self.config = fixture()
        linear = [
            f"linear_attn.{k}"
            for k in ("in_proj_a", "in_proj_b", "in_proj_qkv", "in_proj_z", "out_proj")
        ]
        full = [f"self_attn.{k}_proj" for k in ("q", "k", "v", "o")]
        mlp = [f"mlp.{k}_proj" for k in ("gate", "up", "down")]
        self.config["lora"]["keys"] = linear + full + mlp
        modules = [
            f"model.language_model.layers.{i}.{key}"
            for i in range(32)
            for key in ((full if i % 4 == 3 else linear) + mlp)
        ]
        self.adapter = {
            "peft_type": "LORA",
            "bias": "none",
            "r": 64,
            "lora_alpha": 128,
            "lora_dropout": 0.05,
            "target_modules": modules,
        }
        self.write(self.checkpoint / "adapter_config.json", self.adapter)
        (self.checkpoint / "adapter_model.safetensors").write_bytes(b"pinned-adapter")
        (self.base / "model.safetensors").write_bytes(b"pinned-base")
        pins = {"model.safetensors": digest(self.base / "model.safetensors")}
        provenance = {"config": self.config, "base_sha256": pins}
        progress = {"epoch": 1, "cursor": 0, "optimizer_updates": 1, "attempts": 1}
        self.run = {
            "status": "epoch-complete",
            "checkpoint": self.checkpoint.name,
            "provenance": provenance,
            "progress": progress,
        }
        hashes = {
            n: digest(self.checkpoint / n)
            for n in ("adapter_config.json", "adapter_model.safetensors")
        }
        self.saved = {
            "provenance": provenance,
            "progress": progress,
            "files_sha256": hashes,
        }
        self.write(self.training / "run.json", self.run)
        self.write(self.checkpoint / "progress.json", self.saved)
        self.spec = {
            "training_run_sha256": digest(self.training / "run.json"),
            "config_digest": config_digest(self.config),
            "checkpoint": self.checkpoint.name,
            "progress_sha256": digest(self.checkpoint / "progress.json"),
            "adapter_sha256": hashes,
            "base_sha256": pins,
        }

    def write(self, path, value):
        path.write_text(json.dumps(value))

    def verify(self):
        return verify_source(self.training, self.base, self.spec)

    def test_complete_final_adapter_without_optimizer_deserialization(self):
        checkpoint, config, _ = self.verify()
        self.assertEqual(checkpoint, self.checkpoint)
        self.assertEqual(config, self.config)
        self.assertFalse((checkpoint / "training.pt").exists())

    def test_rejects_partial_or_skipped_training_even_with_updated_run_pin(self):
        for key, value in (("attempts", 2), ("cursor", 1), ("epoch", 0)):
            with self.subTest(key=key):
                run = copy.deepcopy(self.run)
                run["progress"][key] = value
                self.write(self.training / "run.json", run)
                self.spec["training_run_sha256"] = digest(self.training / "run.json")
                with self.assertRaisesRegex(ValueError, "complete pass"):
                    self.verify()

    def test_rejects_adapter_tampering_and_extra_base_shard(self):
        (self.checkpoint / "adapter_model.safetensors").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "adapter bytes"):
            self.verify()
        (self.checkpoint / "adapter_model.safetensors").write_bytes(b"pinned-adapter")
        (self.base / "extra.safetensors").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "tensor inventory"):
            self.verify()

    def test_v20_evaluates_completed_checkpoint_with_skips(self):
        self.run["progress"]["attempts"] += 4
        self.saved["progress"] = self.run["progress"]
        self.write(self.training / "run.json", self.run)
        self.write(self.checkpoint / "progress.json", self.saved)
        self.spec.update(
            evaluation_policy="v20-g0-r",
            training_run_sha256=digest(self.training / "run.json"),
            progress_sha256=digest(self.checkpoint / "progress.json"),
        )
        self.assertEqual(self.verify()[0], self.checkpoint)
        self.run["progress"]["cursor"] = 1
        self.write(self.training / "run.json", self.run)
        self.spec["training_run_sha256"] = digest(self.training / "run.json")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.verify()

    def test_rejects_other_checkpoint_and_changed_progress(self):
        self.spec["checkpoint"] = "../checkpoint-000001-000001"
        with self.assertRaisesRegex(ValueError, "selection changed"):
            self.verify()
        self.spec["checkpoint"] = self.checkpoint.name
        saved = copy.deepcopy(self.saved)
        saved["progress"]["cursor"] = 1
        self.write(self.checkpoint / "progress.json", saved)
        self.spec["progress_sha256"] = digest(self.checkpoint / "progress.json")
        with self.assertRaisesRegex(ValueError, "differs from complete run"):
            self.verify()

    def test_rejects_nonstandard_or_incomplete_adapter(self):
        for key, value in (
            ("use_dora", True),
            ("use_rslora", True),
            ("rank_pattern", {"a": 32}),
            ("target_modules", self.adapter["target_modules"][:-1]),
            (
                "target_modules",
                self.adapter["target_modules"][:-1]
                + [self.adapter["target_modules"][0]],
            ),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_adapter({**self.adapter, key: value}, self.config)

    def test_watchdog_cannot_override_frozen_settings(self):
        with self.assertRaises(ValueError):
            R2WatchdogFactory({"config": {}})(None, {"config": {"timeout": 30}})
        with patch("r2_adapter_audio.HardWatchdog") as watchdog:
            R2WatchdogFactory({"r2_spec": {}, "r2_base": str(self.base)})(
                None, {"model": str(self.base), "config": {"timeout": 30}}
            )
            self.assertEqual(watchdog.call_args.kwargs["startup"], 1200)
            self.assertEqual(watchdog.call_args.args[1]["config"]["timeout"], 30)
        with self.assertRaisesRegex(ValueError, "original R2 base"):
            R2WatchdogFactory({"r2_base": str(self.base)})(
                None, {"model": str(self.training)}
            )

    def test_a152_entrypoint_keeps_audio_guard_and_restores_global_factory(self):
        import submission_entrypoint as entry

        spec_path = self.root / "spec.json"
        self.write(spec_path, self.spec)
        output = self.root / "result"
        argv = [
            "r2",
            "--package",
            str(self.root),
            "--input",
            "audio-input",
            "--dev-a-bundle",
            "audited-dev-a",
            "--training",
            str(self.training),
            "--spec",
            str(spec_path),
            "--output",
            str(output),
        ]
        original = entry.HardWatchdog

        def fail(package, panel, target):
            self.assertIsInstance(entry.HardWatchdog, R2WatchdogFactory)
            self.assertEqual(
                panel,
                {"input": "audio-input", "split": "train", "bundle": "audited-dev-a"},
            )
            self.assertEqual(target, output / "predictions.jsonl")
            raise RuntimeError("synthetic worker failure")

        with (
            patch.object(sys, "argv", argv),
            patch.object(
                entry, "verify_package", return_value={"model_directory": "base"}
            ),
            patch("wiseft_audio.run_panel", side_effect=fail),
            self.assertRaisesRegex(RuntimeError, "synthetic worker failure"),
        ):
            main()
        self.assertIs(entry.HardWatchdog, original)
        self.assertEqual(json.loads((output / "r2-spec.json").read_text()), self.spec)


class R2NumericalTests(unittest.TestCase):
    def test_real_peft_merge_then_mix_without_weight_export(self):
        try:
            import torch
        except ImportError as error:
            raise unittest.SkipTest("Optional CPU PyTorch numerical suite") from error
        if not hasattr(torch, "nn"):
            self.skipTest("Optional CPU PyTorch numerical suite")
        from export_selected_llm_lora import merge_verified
        from peft import LoraConfig, get_peft_model
        from safetensors.torch import save_file

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            base = root / "base"
            base.mkdir()
            torch.manual_seed(2026)
            model = torch.nn.Sequential(torch.nn.Linear(11, 7, bias=False)).half()
            original = model[0].weight.detach().clone()
            save_file({"0.weight": original}, str(base / "model.safetensors"))
            adapted = get_peft_model(
                model, LoraConfig(r=2, lora_alpha=4, target_modules=["0"])
            )
            layer = adapted.base_model.model[0]
            with torch.no_grad():
                layer.lora_A["default"].weight.normal_(std=0.1)
                layer.lora_B["default"].weight.normal_(std=0.1)
                delta = layer.get_delta_weight("default").half()
                endpoint = original + delta
            checkpoint = root / "adapter"
            adapted.save_pretrained(checkpoint, safe_serialization=True)
            merged, hashes = merge_verified(adapted, checkpoint, 1)
            self.assertEqual(set(hashes), {"0.weight"})
            self.assertTrue(torch.equal(merged[0].weight, endpoint))
            mix_merged(merged, base, 0.35, chunk_elements=5)
            expected = (original.float() * 0.65 + endpoint.float() * 0.35).half()
            self.assertTrue(torch.equal(merged[0].weight, expected))
            self.assertFalse((root / "model.safetensors").exists())

    def test_mixing_uses_rounded_fp16_endpoint_with_bounded_chunks(self):
        try:
            import torch
        except ImportError as error:
            raise unittest.SkipTest("Optional CPU PyTorch numerical suite") from error
        if not hasattr(torch, "nn"):
            self.skipTest("Optional CPU PyTorch numerical suite")
        from safetensors.torch import save_file

        with tempfile.TemporaryDirectory() as folder:
            torch.manual_seed(2026)
            base = torch.randn(7, 11).to(torch.bfloat16)
            endpoint = (base.float() + torch.randn(7, 11) * 0.1).half()
            save_file({"weight": base}, str(Path(folder) / "model.safetensors"))
            for alpha in (0.0, 0.15, 0.25, 0.35, 1.0):
                model = torch.nn.Linear(11, 7, bias=False).half()
                model.weight.data.copy_(endpoint)
                expected = (
                    base.half().float() * (1 - alpha) + endpoint.float() * alpha
                ).half()
                sizes = []
                from wiseft_audio import interpolate

                def observe(original, merged, second, coefficients, sizes=sizes):
                    sizes.append(original.numel())
                    return interpolate(original, merged, second, coefficients)

                with patch("r2_adapter_audio.interpolate", side_effect=observe):
                    mix_merged(model, folder, alpha, chunk_elements=5)
                self.assertTrue(torch.equal(model.weight, expected))
                self.assertLessEqual(max(sizes), 5)

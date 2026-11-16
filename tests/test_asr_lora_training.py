import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_kaggle_v5_asr import verified_smoke_checkpoint
from train_asr_lora_cuda import (
    decoder_modules,
    digest,
    smoke_control,
    training_epochs,
    verified_data,
    verify_resume,
    verify_warm_start_adapter,
    warm_start_evidence,
)


class ASRLoRATrainingTests(unittest.TestCase):
    def test_asr3_checks_injected_layers_instead_of_compacted_target_strings(self):
        expected = ["model.language_model.layers.0.self_attn.q_proj"]
        adapter = SimpleNamespace(
            r=8, lora_alpha=16, lora_dropout=0.05, target_modules=["q_proj"]
        )
        layers = [(expected[0], SimpleNamespace(lora_A={"default": object()}))]
        model = SimpleNamespace(
            peft_config={"default": adapter},
            get_base_model=lambda: SimpleNamespace(named_modules=lambda: iter(layers)),
        )
        config = {"rank": 8, "alpha": 16, "dropout": 0.05}
        self.assertEqual(verify_warm_start_adapter(model, config, expected), expected)
        layers.append(("model.audio_tower.q_proj", layers[0][1]))
        with self.assertRaisesRegex(ValueError, "frozen recipe"):
            verify_warm_start_adapter(model, config, expected)
        layers.clear()
        with self.assertRaisesRegex(ValueError, "frozen recipe"):
            verify_warm_start_adapter(model, config, expected)
        layers.append((expected[0], SimpleNamespace(lora_A={"default": object()})))
        adapter.r = 16
        with self.assertRaisesRegex(ValueError, "frozen recipe"):
            verify_warm_start_adapter(model, config, expected)

    def test_asr3_warm_start_rejects_wrong_parent_and_source(self):
        config = {
            "rank": 8,
            "alpha": 16,
            "dropout": 0.05,
            "learning_rate": 0.0001,
            "accumulation": 8,
            "seed": 2026,
        }
        provenance = {
            "data_manifest_sha256": "data",
            "model_manifest_sha256": "model",
            "config": config,
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "lifemate-provenance.json").write_text(json.dumps(provenance))
            (root / "adapter_model.safetensors").write_bytes(b"synthetic")
            (root / "adapter_config.json").write_text("{}")
            state = root / "trainer_state.json"
            state.write_text(json.dumps({"global_step": 792, "max_steps": 792}))
            self.assertEqual(warm_start_evidence(root, provenance)["source_steps"], 792)
            with self.assertRaisesRegex(ValueError, "source data or base"):
                warm_start_evidence(
                    root, {**provenance, "data_manifest_sha256": "other"}
                )
            state.write_text(json.dumps({"global_step": 750, "max_steps": 792}))
            with self.assertRaisesRegex(ValueError, "completed ASR2"):
                warm_start_evidence(root, provenance)

    def test_epoch_extension_is_explicit_bounded_and_changes_resume_provenance(self):
        self.assertEqual(training_epochs({}), 1)
        self.assertEqual(training_epochs({"epochs": 2}), 2)
        for value in (0, 3, -1, True, 1.5, "2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                training_epochs({"epochs": value})
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            checkpoint = root / "checkpoint-396"
            checkpoint.mkdir()
            (checkpoint / "lifemate-provenance.json").write_text(
                json.dumps({"config": {"epochs": 1}})
            )
            with self.assertRaisesRegex(ValueError, "provenance mismatch"):
                verify_resume(root / "new", {"config": {"epochs": 2}}, checkpoint)

    def bundle(self, root, *, same_audio=False, overlap_sources=False):
        (root / "audio").mkdir()
        (root / "audio/a.wav").write_bytes(b"a")
        (root / "audio/b.wav").write_bytes(b"a" if same_audio else b"b")
        for split, name in (("train", "a"), ("train-heldout", "b")):
            (root / f"{split}.jsonl").write_text(
                json.dumps({"audio": f"audio/{name}.wav", "text": "synthetic"}) + "\n"
            )
        (root / "source-partitions.json").write_text(
            json.dumps(
                {"train": ["a"], "train-heldout": ["a" if overlap_sources else "b"]}
            )
        )
        manifest = {
            "kind": "original-train-only-asr-v5",
            "counts": {
                s: {"audio": 1, "sources": 1} for s in ("train", "train-heldout")
            },
            "files_sha256": {
                str(p.relative_to(root)): digest(p)
                for p in root.rglob("*")
                if p.is_file()
            },
        }
        (root / "manifest.json").write_text(json.dumps(manifest))

    def test_verified_data_rejects_changed_bytes_and_heldout_overlap(self):
        for change in ("none", "bytes", "audio", "source"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                self.bundle(
                    root,
                    same_audio=change == "audio",
                    overlap_sources=change == "source",
                )
                if change == "bytes":
                    (root / "audio/a.wav").write_bytes(b"changed")
                if change == "none":
                    rows, _ = verified_data(root)
                    self.assertEqual(len(rows["train"]), 1)
                else:
                    with self.assertRaises(ValueError):
                        verified_data(root)

    def test_data_manifest_cannot_escape_bundle(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.bundle(root)
            manifest = json.loads((root / "manifest.json").read_text())
            manifest["files_sha256"]["../escape"] = "wrong"
            (root / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                verified_data(root)

    def test_decoder_lora_excludes_audio_projector_and_lm_head(self):
        names = [
            "model.language_model.layers.0.self_attn.q_proj",
            "model.language_model.layers.0.mlp.down_proj",
            "model.audio_tower.layers.0.self_attn.q_proj",
            "model.multi_modal_projector.linear_1",
            "lm_head",
        ]
        self.assertEqual(decoder_modules(names), sorted(names[:2]))
        with self.assertRaises(ValueError):
            decoder_modules(names[2:])

    def test_prepared_resume_rejects_source_data_or_config_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prior, payload = root / "prior", root / "payload"
            checkpoint = prior / "checkpoint-5"
            checkpoint.mkdir(parents=True)
            (payload / "scripts").mkdir(parents=True)
            (payload / "training-data").mkdir()
            trainer = payload / "scripts/train_asr_lora_cuda.py"
            trainer.write_text("synthetic source")
            (payload / "training-data/manifest.json").write_text("{}")
            (payload / "training-config.json").write_text('{"rank":8}')
            provenance = {
                "trainer_sha256": digest(trainer),
                "data_manifest_sha256": digest(payload / "training-data/manifest.json"),
                "config": {"rank": 8},
            }
            (prior / "summary.json").write_text('{"status":"smoke-complete","steps":5}')
            (prior / "run.json").write_text(
                json.dumps({"provenance": provenance, "checkpoint": "checkpoint-5"})
            )
            (checkpoint / "lifemate-provenance.json").write_text(json.dumps(provenance))
            (checkpoint / "trainer_state.json").write_text(
                '{"global_step":5,"max_steps":396}'
            )
            for name in (
                "optimizer.pt",
                "scheduler.pt",
                "rng_state.pth",
                "adapter_model.safetensors",
            ):
                (checkpoint / name).touch()
            self.assertEqual(
                verified_smoke_checkpoint(prior, payload, root / "output"), checkpoint
            )
            for name in (
                "scripts/train_asr_lora_cuda.py",
                "training-data/manifest.json",
                "training-config.json",
            ):
                path = payload / name
                original = path.read_text()
                path.write_text('{"changed":true}')
                with self.assertRaisesRegex(ValueError, "differs"):
                    verified_smoke_checkpoint(prior, payload, root / "output")
                path.write_text(original)

    def test_smoke_stops_at_optimizer_boundary_and_saves_for_resume(self):
        for limit, step, expected in [(5, 4, False), (5, 5, True), (None, 5, False)]:
            control = SimpleNamespace(should_training_stop=False, should_save=False)
            self.assertIs(smoke_control(limit, step, control), control)
            self.assertEqual(control.should_training_stop, expected)
            self.assertEqual(control.should_save, expected)

    def test_resume_requires_identical_complete_checkpoint_and_fresh_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output, ckpt = root / "output", root / "checkpoint-50"
            ckpt.mkdir()
            provenance = {"model": "pinned", "data": "fixed"}
            (ckpt / "lifemate-provenance.json").write_text(json.dumps(provenance))
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                verify_resume(output, provenance, ckpt)
            for name in (
                "optimizer.pt",
                "scheduler.pt",
                "rng_state.pth",
                "adapter_model.safetensors",
            ):
                (ckpt / name).touch()
            state = ckpt / "trainer_state.json"
            state.write_text('{"global_step":50,"max_steps":400}')
            verify_resume(output, provenance, ckpt)
            with self.assertRaisesRegex(ValueError, "provenance"):
                verify_resume(output, {"model": "other"}, ckpt)
            state.write_text('{"global_step":400,"max_steps":400}')
            with self.assertRaisesRegex(ValueError, "completed"):
                verify_resume(output, provenance, ckpt)
            output.mkdir()
            with self.assertRaisesRegex(ValueError, "fresh"):
                verify_resume(output, provenance, None)


if __name__ == "__main__":
    unittest.main()

import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from v22_evaluate import (
    checkpoint_spec,
    pending_panels,
    retained_checkpoints,
    selected_ids,
)
from v22_prepare import evaluation_assets, selected_asr
from v22_resume import locate_resume
from v22_training import (
    batch_positions,
    epoch_rows,
    fingerprint,
    load_arm,
    planned_updates,
    probe_stop,
    save_checkpoint,
    sha,
    train,
)

from lifemate.run_io import atomic_json


class V22TrainingTests(unittest.TestCase):
    def test_checkpoint_spec_reports_selected_checkpoint_skips(self):
        config = {
            "job": "selected-checkpoint",
            "arm": {"datasets": {}},
            "evaluation_spec": {"skipped_steps": 3, "controller": {}},
        }
        original = copy.deepcopy(config)
        with tempfile.TemporaryDirectory() as temporary:
            checkpoint = Path(temporary)
            atomic_json(checkpoint / "input-provenance.json", {"source": "fixture"})
            for skips in (0, 7):
                with self.subTest(skips=skips):
                    record = {
                        "state": {"skips": skips},
                        "adapter_sha256": {"adapter_config.json": "selected-pin"},
                    }
                    atomic_json(checkpoint / "training.json", record)
                    before = (checkpoint / "training.json").read_bytes()
                    spec = checkpoint_spec(config, checkpoint)
                    self.assertEqual(spec["skipped_steps"], skips)
                    self.assertEqual(spec["adapter_sha256"], record["adapter_sha256"])
                    self.assertEqual(
                        spec["checkpoint_record_sha256"],
                        sha(checkpoint / "training.json"),
                    )
                    self.assertEqual(
                        (checkpoint / "training.json").read_bytes(), before
                    )
        self.assertEqual(config, original)

    def test_selected_asr_replaces_metadata_and_pins_without_reading_weights(self):
        from v22_jobs import digest
        from v208_g1_eval_worker import stage_asr

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            metadata, mount = root / "metadata", root / "mount"
            metadata.mkdir()
            mount.mkdir()
            payloads = {
                "config.json": b'{"model_type":"whisper"}',
                "preprocessor_config.json": b'{"sampling_rate":16000}',
                "vocab.json": b"{}",
            }
            pins = {name: digest(value) for name, value in payloads.items()}
            for name, value in payloads.items():
                (metadata / name).write_bytes(value)
                (mount / name).write_bytes(value)
            (mount / "model.safetensors").write_bytes(b"fixture remote weights")
            pins["model.safetensors"] = sha(mount / "model.safetensors")
            record = root / "record.json"
            atomic_json(
                record, {"name": "W-PM", "kind": "whisper", "files_sha256": pins}
            )
            original = {"asr_sha256": {"old": "pin"}, "controller": {"timeout": 30}}
            assets = {
                "asr/chat_template.jinja": b"stale",
                "g1-evaluation/audio.jsonl": b"[]",
            }
            updated, spec, settings = selected_asr(assets, original, record, metadata)
            self.assertEqual(original["asr_sha256"], {"old": "pin"})
            self.assertEqual(spec["asr_sha256"], pins)
            self.assertEqual(spec["controller"], original["controller"])
            self.assertEqual(settings["asr_name"], "W-PM")
            self.assertEqual(settings["asr_kind"], "whisper")
            self.assertNotIn("asr/chat_template.jinja", updated)
            self.assertNotIn("asr/model.safetensors", updated)
            self.assertEqual(updated["g1-evaluation/audio.jsonl"], b"[]")
            stage = root / "stage"
            for name, value in updated.items():
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value)
            staged = stage_asr(mount, stage / "asr", spec["asr_sha256"])
            self.assertTrue((staged / "model.safetensors").is_symlink())
            (metadata / "config.json").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "differs from B's"):
                selected_asr(assets, original, record, metadata)

    def test_training_input_preserves_measured_asr_metadata(self):
        from v208_g1_eval_worker import stage_asr

        payloads = {
            "asr/config.json": b'{"model_type":"measured-asr"}',
            "asr/chat_template.jinja": b"measured template",
            "g1-evaluation/manifest.json": b"{}",
            "spec.json": b"{}",
        }
        assets = evaluation_assets(
            {"files": {k: base64.b64encode(v).decode() for k, v in payloads.items()}}
        )
        self.assertNotIn("spec.json", assets)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            mount = root / "mount"
            mount.mkdir()
            (mount / "config.json").write_bytes(b"original config differs")
            (mount / "model.safetensors").write_bytes(b"test weights")
            for name, value in assets.items():
                path = root / "stage" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value)
            pins = {
                name: sha(root / "stage/asr" / name)
                for name in ("config.json", "chat_template.jinja")
            }
            pins["model.safetensors"] = sha(mount / "model.safetensors")
            staged = stage_asr(mount, root / "stage/asr", pins)
            self.assertEqual(
                (staged / "config.json").read_bytes(), payloads["asr/config.json"]
            )
            self.assertTrue((staged / "model.safetensors").is_symlink())

    def setUp(self):
        self.arm = {
            "init": "retained",
            "datasets": {"GOLD_DEV": "all", "REPLAY": 2},
            "epochs": 3,
            "learning_rate": 2.5e-5,
            "gradient_accumulation": 4,
            "warmup_ratio": 0.03,
            "seed": 2026,
            "final_all_data": False,
            "time_cap_hours": 22,
        }
        self.pools = {
            "GOLD_DEV": [{"id": "train_1", "parent_id": "train_1"}],
            "REPLAY": [
                {"id": "copy" + str(n), "parent_id": "train_" + str(n)}
                for n in range(2, 6)
            ],
        }

    def test_new_arm_is_only_a_json_entry(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "arms.json"
            atomic_json(path, {"a-new-name": self.arm})
            self.assertEqual(load_arm(path, "a-new-name"), self.arm)
            self.arm["datasets"] = {"GOLD_ALL": "all"}
            atomic_json(path, {"a-new-name": self.arm})
            with self.assertRaises(ValueError):
                load_arm(path, "a-new-name")

    def test_train_passes_linear_names_to_peft_before_loading_adapter(self):
        class Linear:
            pass

        class Configured(Exception):
            pass

        names = ["model.layers.0.self_attn.q_proj", "lm_head"]
        model = SimpleNamespace(
            named_modules=lambda: (
                [(n, Linear()) for n in names] + [("model.embed_tokens", object())]
            )
        )

        def configure(received_model, config):
            self.assertIs(received_model, model)
            self.assertEqual(set(config.target_modules), set(names))
            self.assertEqual((config.r, config.lora_alpha), (64, 128))
            raise Configured

        modules = {
            "torch": SimpleNamespace(
                manual_seed=lambda _: None,
                cuda=SimpleNamespace(manual_seed_all=lambda _: None),
                float16="float16",
                nn=SimpleNamespace(Linear=Linear),
            ),
            "peft": SimpleNamespace(
                LoraConfig=SimpleNamespace,
                TaskType=SimpleNamespace(CAUSAL_LM="CAUSAL_LM"),
                get_peft_model=configure,
            ),
            "peft.helpers": SimpleNamespace(disable_input_dtype_casting=None),
            "transformers": SimpleNamespace(
                AutoModelForCausalLM=SimpleNamespace(
                    from_pretrained=lambda *a, **kw: model
                )
            ),
        }
        with (
            patch.dict("sys.modules", modules),
            patch("p2_training_runtime.configure_training_attention", return_value={}),
            self.assertRaises(Configured),
        ):
            train({"arm": self.arm, "pools": {}}, "base", Path("unused"), 2700)

    def test_epochs_exclude_dev_and_sample_replay_without_replacement(self):
        first = epoch_rows(self.arm, self.pools, 0, {"train_2"})
        self.assertEqual(first, epoch_rows(self.arm, self.pools, 0, {"train_2"}))
        self.assertEqual(len(first), 3)
        self.assertEqual(len({r["id"] for r in first}), 3)
        self.assertNotIn("train_2", {r["parent_id"] for r in first})
        self.assertEqual(planned_updates(self.arm, self.pools, {"train_2"}), 3)
        self.pools["GOLD_DEV"][0]["ancestor_ids"] = ["private_test_1"]
        with self.assertRaises(ValueError):
            epoch_rows(self.arm, self.pools, 0, set())

    def test_update_does_not_cross_checkpoint_or_epoch_boundary(self):
        self.assertEqual(batch_positions(478, 1178, 4, 478), [478, 479])
        self.assertEqual(batch_positions(1176, 1178, 4, 1176), [1176, 1177])

    def test_only_completed_probe_scores_drive_collapse(self):
        good = {"complete": True, "value": 80, "timeouts": 0}
        low = {"complete": True, "value": 40, "timeouts": 0}
        self.assertIsNone(probe_stop([good, low, {"complete": False}]))
        self.assertEqual(
            probe_stop([good, low, {"complete": False}, low]), "two-consecutive-low-H20"
        )
        self.assertIsNone(probe_stop([good, low, good, low]))
        self.assertEqual(probe_stop([dict(good, timeouts=8)]), "H20-timeouts")

    def test_checkpoint_is_atomic_pinned_resumable_and_queue_upgrades(self):
        def save_model(path, **kwargs):
            path.mkdir()
            (path / "adapter_model.safetensors").write_bytes(b"test tensor payload")
            atomic_json(path / "adapter_config.json", {"r": 64})

        fake_torch = SimpleNamespace(
            save=lambda value, path: atomic_json(path, value),
            get_rng_state=lambda: [1, 2],
            cuda=SimpleNamespace(get_rng_state_all=lambda: [[3, 4]]),
        )
        optimizer = SimpleNamespace(
            zero_grad=lambda **kw: None, state_dict=lambda: {"step": 120}
        )
        scaler = SimpleNamespace(state_dict=lambda: {"scale": 1024})
        config = {"arm": self.arm, "pool_pins": {"GOLD_DEV": "pin"}}
        state = {
            "fingerprint": fingerprint(self.arm, config["pool_pins"]),
            "sources_seen": 480,
            "cursor": 480,
            "epoch": 0,
        }
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.dict("sys.modules", {"torch": fake_torch}),
        ):
            work = Path(temporary)
            atomic_json(
                work / "input-provenance.json", {"base_pins": {"model": "base"}}
            )
            model = SimpleNamespace(save_pretrained=save_model)
            checkpoint = save_checkpoint(
                model,
                optimizer,
                scaler,
                state,
                config,
                work,
                epoch_end=False,
                final=False,
            )
            receipt = json.loads((checkpoint / "resume-receipt.json").read_text())
            contract = {
                "receipt_sha256": sha(checkpoint / "resume-receipt.json"),
                "next_position": receipt["next_position"],
            }
            self.assertEqual(
                locate_resume(work, contract, config), checkpoint.resolve()
            )
            self.assertFalse(list((work / "checkpoints").glob(".creating-*")))
            self.assertEqual(pending_panels(work), [(checkpoint.name, "H20")])
            save_checkpoint(
                model,
                optimizer,
                scaler,
                state,
                config,
                work,
                epoch_end=False,
                final=True,
            )
            self.assertEqual(len(pending_panels(work)), 3)
            (checkpoint / "optimizer.pt").write_text("corrupted")
            with self.assertRaises(ValueError):
                locate_resume(work, contract, config)

    def test_retention_preserves_best_epoch_latest_and_unmeasured(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            for cursor, score in [
                (480, 80),
                (960, 70),
                (1178, 60),
                (1440, 65),
                (1920, None),
            ]:
                name = f"c{cursor:08d}"
                atomic_json(
                    work / "checkpoints" / name / "training.json",
                    {"epoch_end": cursor == 1178},
                )
                if score is not None:
                    atomic_json(
                        work / "evaluation" / name / "H20.summary.json",
                        {"value": score, "sources_seen": cursor},
                    )
            atomic_json(work / "latest.json", {"checkpoint": "c00001440"})
            self.assertEqual(
                retained_checkpoints(work),
                {"c00000480", "c00001178", "c00001440", "c00001920"},
            )

    def test_smoke_subsets_leave_registered_panel_order_unchanged(self):
        config = {"h20_ids": ["h3", "h1"], "evaluation_limits": {"A152": 12}}
        manifest = {"panels": {"A152": list(range(152)), "H150": list(range(150))}}
        before = copy.deepcopy(manifest)
        self.assertEqual(selected_ids(config, "A152", manifest), list(range(12)))
        self.assertEqual(selected_ids(config, "H20", manifest), ["h3", "h1"])
        self.assertEqual(selected_ids(config, "H150", manifest), list(range(150)))
        self.assertEqual(manifest, before)


if __name__ == "__main__":
    unittest.main()

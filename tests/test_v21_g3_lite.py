import base64
import copy
import hashlib
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from v20_train_core import fit_recipe
from v21_g3_lite import (
    KINDS,
    digest,
    prepare_public_reference,
    public_support,
    recipe,
    require_final,
    scale_initial_delta,
    validate_start,
)
from v21_training import AUTHORIZATION, PROBE_RULE
from v2010_stable import budget, evaluation_reserve, fingerprint


class G3LiteTests(unittest.TestCase):
    def fixture(self):
        rows = [
            {"id": ("train_" if kind == "gold" else kind + "_") + str(i), "kind": kind}
            for kind, count in KINDS.items()
            for i in range(count)
        ]
        spec = {
            "job": "winner",
            "alpha": 0.7,
            "controller": {"timeout": 30},
            "base_sha256": {"base": "pinned"},
            "asr_sha256": {"asr": "pinned"},
            "asr_manifest_sha256": "asr",
            "inference_transform": "untied-merge-cache-i10",
        }
        parent = {
            "job": "winner",
            "learning_rate": 2.5e-5,
            "gradient_accumulation": 4,
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "controller": spec["controller"],
        }
        support = {
            "reported_by_user": True,
            "validated_samples": 634,
            "s2_disaster_pass": True,
            "spec_digest": digest(spec),
            "submission_sha256": "a" * 64,
            "public_score": 33.25,
            "baseline_public": 32.65,
            "reported_at": "2026-11-12T21:00:00+07:00",
        }
        config = dict(
            parent,
            job="final",
            authorization=AUTHORIZATION,
            initiative="V21",
            variant="G3",
            fit_arm="G3-lite",
            epochs=1,
            rank=64,
            supervision="all",
            parallelism="single",
            compact_json=False,
            lora_input_autocast=True,
            grad_clip=1.0,
            warmup_ratio=0.05,
            learning_rate=1.25e-5,
            collapse_guard=PROBE_RULE,
            attempt_cap_seconds=21600,
            hard_wall_seconds=5400,
            excluded_ancestry=[],
            selection_metric="public",
            parent_recipe=parent,
            warm_start_spec=spec,
            public_support=support,
            source_ids=[r["id"] for r in rows],
            messages_sha256="rows",
            probe_ids=[r["id"] for r in rows[:20]],
            g3_manifest={
                "sources": 6941,
                "kinds": KINDS,
                "messages_sha256": "rows",
                "g1_eligible": False,
                "contains_train_split_dev_ancestors": True,
            },
        )
        return config, rows

    def test_half_lr_six_hour_runtime_route_and_calendar(self):
        config, rows = self.fixture()
        self.assertEqual(fit_recipe(config, rows), recipe(config, rows))
        self.assertEqual(budget(config), 21600)
        self.assertEqual(evaluation_reserve(config), 0)
        plan = {"phase": "G3", "authorization": AUTHORIZATION}
        with self.assertRaisesRegex(ValueError, "08:00"):
            validate_start(
                plan, config, now=datetime.fromisoformat("2026-11-13T07:59:59+07:00")
            )
        validate_start(
            plan, config, now=datetime.fromisoformat("2026-11-13T08:00:00+07:00")
        )
        for key, value in (
            ("epochs", 2),
            ("learning_rate", 2.5e-5),
            ("hard_wall_seconds", 21601),
            ("collapse_guard", {}),
            ("selection_metric", "A152"),
            ("gradient_accumulation", 16),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                recipe(dict(config, **{key: value}), rows)

    def test_public_threshold_identity_and_no_test_sources(self):
        config, rows = self.fixture()
        public_support(config["public_support"], config["warm_start_spec"])
        for key, value in (
            ("public_score", 33.249),
            ("public_score", float("nan")),
            ("reported_by_user", False),
            ("s2_disaster_pass", False),
            ("validated_samples", 633),
            ("spec_digest", "other"),
            ("reported_at", "2026-11-13T12:00:01+07:00"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                public_support(
                    dict(config["public_support"], **{key: value}),
                    config["warm_start_spec"],
                )
        changed = copy.deepcopy(rows)
        changed[-1]["parent_id"] = "public_0001"
        with self.assertRaisesRegex(ValueError, "no test data"):
            recipe(config, changed)
        with self.assertRaises(ValueError):
            recipe(config, rows[:-1])

    def test_partial_checkpoint_reaches_public_without_dev_accuracy_gate(self):
        config, rows = self.fixture()
        spec = dict(
            config["warm_start_spec"],
            job="final",
            alpha=1.0,
            adapter_sha256={"adapter_model.safetensors": "weights"},
            checkpoint_complete=False,
            checkpoint_record_sha256="record",
            training_provenance_sha256="provenance",
        )
        ref = {
            "final_training": "G3-lite",
            "training": False,
            "promotion": False,
            "s2_disaster_pending": True,
            "fit_receipt": digest(spec),
            "quality": {
                "status": "V21_G3_LITE_PUBLIC_CANDIDATE",
                "public_candidate": True,
                "heldout_reused_for_final_training": True,
                "selection_metric": "public",
            },
            "g3_lite_support": {
                "config": config,
                "source_rows": rows,
                "checkpoint": {"adapter_sha256": spec["adapter_sha256"]},
                "checkpoint_record_sha256": "record",
                "provenance_sha256": "provenance",
                "selection": {
                    "best_probe": {"job": "final", "score": 20},
                    "second_probe": None,
                },
            },
        }
        require_final(ref, spec)
        for change in ({"alpha": 0.7}, {"job": "unselected"}, {"adapter_sha256": {}}):
            with self.assertRaises(ValueError):
                require_final(ref, dict(spec, **change))

    def test_public_preparation_binds_partial_checkpoint_and_rejects_changed_receipt(
        self,
    ):
        config, rows = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, collected, selection = (
                root / "repo",
                root / "collected",
                root / "selection",
            )
            (repo / "scripts").mkdir(parents=True)
            (collected / "fit").mkdir(parents=True)
            selection.mkdir()

            def write(path, value):
                path.write_text(json.dumps(value))
                return hashlib.sha256(path.read_bytes()).hexdigest()

            source = repo / "scripts/v20_g1_evaluate.py"
            source.write_text("# pinned inference source\n")
            files = {
                "bundle/config.json": json.dumps(config).encode(),
                "bundle/messages.jsonl": b"\n".join(
                    json.dumps(row).encode() for row in rows
                ),
                "scripts/v20_g1_evaluate.py": source.read_bytes(),
            }
            plan = {
                "job": "final",
                "phase": "G3",
                "authorization": AUTHORIZATION,
                "model": config["model"],
                "packages": {},
                "template_sha256": "template",
                "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
                "pins": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
            }
            plan_path = root / "plan.json"
            plan_pin = write(plan_path, plan)
            provenance = {
                "job": "final",
                "plan_sha256": plan_pin,
                "file_pins": plan["pins"],
                "base_pins": config["warm_start_spec"]["base_sha256"],
            }
            write(collected / "input-provenance.json", provenance)
            training = {
                "source_config": config,
                "adapter_sha256": {"adapter_model.safetensors": "weights"},
                "guard": {"fingerprint": fingerprint(config)},
                "complete": False,
                "next_position": {"epoch": 0, "cursor": 240},
                "skipped_steps": 0,
            }
            record_pin = write(collected / "fit/training.json", training)
            receipt = {
                "fingerprint": fingerprint(config),
                "next_position": training["next_position"],
                "files_sha256": {
                    "training.json": record_pin,
                    "adapter/adapter_model.safetensors": "weights",
                },
            }
            write(collected / "fit/resume-receipt.json", receipt)
            quality_pin = write(
                selection / "h20.json", {"score": 20, "expected": 20, "complete": True}
            )
            write(
                selection / "report.json",
                {
                    "quality_sha256": quality_pin,
                    "arm": "G3-lite",
                    "probe_scope": "training_diagnostic",
                    "best_probe": {"job": "final", "score": 20},
                    "second_probe": None,
                },
            )
            write(
                collected / "collection.json",
                {"job": "final", "files_sha256": {"fit/training.json": record_pin}},
            )
            result = prepare_public_reference(
                plan_path, collected, selection, repo, root / "public"
            )
            self.assertEqual(result["final_training"], "G3-lite")
            self.assertTrue(result["s2_disaster_pending"])
            self.assertNotIn("A152", result["quality"])
            with self.assertRaisesRegex(ValueError, "overwrite"):
                prepare_public_reference(
                    plan_path, collected, selection, repo, root / "public"
                )
            receipt["next_position"]["cursor"] = 480
            write(collected / "fit/resume-receipt.json", receipt)
            with self.assertRaisesRegex(ValueError, "provenance changed"):
                prepare_public_reference(
                    plan_path, collected, selection, repo, root / "changed"
                )

    def test_wise_initialization_matches_scaled_parent_and_survives_save_restore(self):
        try:
            import torch
            from peft import LoraConfig, get_peft_model
        except ImportError:
            self.skipTest("Optional CPU torch/PEFT unavailable")
        from v20_g0_cuda import restore_adapter

        def model():
            return get_peft_model(
                torch.nn.Sequential(torch.nn.Linear(3, 2)),
                LoraConfig(r=2, lora_alpha=4, target_modules=["0"]),
            )

        parent = model()
        with torch.no_grad():
            for name, value in parent.named_parameters():
                if "lora_" in name:
                    value.fill_(0.375)
        parent.eval()
        child = copy.deepcopy(parent)
        for layer in parent.modules():
            if hasattr(layer, "set_scale"):
                layer.set_scale("default", 0.7)
        value = torch.tensor([[0.2, 0.4, 0.6]])
        expected = parent(value)
        self.assertEqual(scale_initial_delta(child, 0.7), 1)
        self.assertTrue(torch.allclose(child(value), expected))
        with tempfile.TemporaryDirectory() as tmp:
            child.save_pretrained(tmp, safe_serialization=True)
            restored = copy.deepcopy(parent)
            for layer in restored.modules():
                if hasattr(layer, "set_scale"):
                    layer.set_scale("default", 1.0)
            restore_adapter(restored, Path(tmp))
            self.assertTrue(torch.allclose(restored(value), expected))
            self.assertEqual(
                json.loads((Path(tmp) / "adapter_config.json").read_text())[
                    "lora_alpha"
                ],
                4,
            )


if __name__ == "__main__":
    unittest.main()

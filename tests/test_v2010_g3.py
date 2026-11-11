import base64
import copy
import hashlib
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from v20_train_core import fit_recipe
from v2010_epoch import decision
from v2010_g3 import CUTOFF, digest, final_rows, prepare, recipe, validate_start
from v2010_runtime import locate_parent
from v2010_score import boundary
from v2010_stable import GUARD, fingerprint, sha, source_order


class WarmStartTests(unittest.TestCase):
    def test_passing_retained_tail_initializes_g3_from_its_final_checkpoint(self):
        from test_v2010_tail import RetainedTailTests

        cfg, rows, _ = self.fixture()
        parent, _ = RetainedTailTests().fixture()
        parent.update(job="fit", excluded_ancestry=cfg["probe_ids"])
        support = cfg["g1_support"]
        support["config"] = parent
        support["parent_sources"] = [{"id": sid} for sid in parent["source_ids"]]
        support["checkpoint"]["sources"] = 1721
        support["context"]["arm"] = "I18"
        support["verdict"] = decision(
            support["quality"],
            support["context"],
            support["collection"],
            support["wall"],
        )
        support["verdict"]["spec_sha256"] = support["spec_sha256"]
        cfg.update(gradient_accumulation=4, learning_rate=1.25e-5)
        cfg["g3_projection"]["parent_fingerprint"] = fingerprint(parent)
        self.assertEqual(recipe(cfg, rows)["schedule_total_updates"], 387)
        with self.assertRaisesRegex(ValueError, "full G3 epoch"):
            recipe({**cfg, "initiative": "I18"}, rows)

    def test_actual_lora_warm_start_restores_every_tensor_and_rejects_partial_state(
        self,
    ):
        try:
            import torch
            from peft import LoraConfig, get_peft_model, get_peft_model_state_dict
            from safetensors.torch import save_file
        except ImportError:
            self.skipTest("Optional CPU torch/PEFT unavailable")
        from v20_g0_cuda import restore_adapter

        def model():
            return get_peft_model(
                torch.nn.Sequential(torch.nn.Linear(3, 2)),
                LoraConfig(r=2, lora_alpha=4, target_modules=["0"]),
            )

        parent, child = model(), model()
        with torch.no_grad():
            for name, parameter in parent.named_parameters():
                if "lora_" in name:
                    parameter.fill_(0.375)
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "adapter"
            parent.save_pretrained(target, safe_serialization=True)
            restore_adapter(child, target)
            expected = get_peft_model_state_dict(parent)
            restored = get_peft_model_state_dict(child)
            self.assertTrue(
                all(torch.equal(expected[k], restored[k]) for k in expected)
            )
            partial = dict(expected)
            partial.pop(next(iter(partial)))
            save_file(partial, target / "adapter_model.safetensors")
            with self.assertRaisesRegex(ValueError, "complete training model"):
                restore_adapter(child, target)

    def fixture(self, epoch=1):
        rows = [
            {"id": str(i), "kind": "gold", "function_masked": i < 464}
            for i in range(1545)
        ]
        rows += [{"id": "I06", "kind": "program"}, {"id": "I07", "kind": "program"}]
        parent_rows = [{"id": str(i), "kind": "gold"} for i in range(100)]
        parent = {
            "job": "fit",
            "authorization": "USER-APPROVED v20.10",
            "variant": "G1",
            "fit_arm": "S1",
            "epochs": 2,
            "rank": 64,
            "supervision": "all",
            "parallelism": "single",
            "compact_json": False,
            "lora_input_autocast": True,
            "grad_clip": 1.0,
            "warmup_ratio": 0.05,
            "collapse_guard": GUARD,
            "attempt_cap_seconds": 43200,
            "hard_wall_seconds": 12600,
            "learning_rate": 1e-4,
            "gradient_accumulation": 16,
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "source_ids": [r["id"] for r in parent_rows],
            "excluded_ancestry": [str(i) for i in range(100, 120)],
            "messages_sha256": "parent-pin",
            "controller": {"timeout": 30},
        }
        quality = {
            "public_candidate": True,
            "panels": {
                "H150": {"complete": True, "score": 60, "execution_errors": 0},
                "A152": {"complete": True, "score": 35, "execution_errors": 0},
            },
        }
        context = {
            "arm": "S1",
            "epoch": epoch,
            "guard_status": "CONTINUE",
            "parent_job": "fit",
            "evaluation_job": "eval",
            "evaluation_cap_seconds": 7200,
            "prior_charged_seconds": 18000,
        }
        collection = {"job": "eval", "gpu_hours_actual": 1.0}
        wall = {"hard_budget_seconds": 7200, "elapsed_seconds": 3500.0}
        spec = {
            "job": "fit",
            "checkpoint_complete": True,
            "alpha": 1.0,
            "inference_transform": "untied-merge-cache-i10",
            "controller": parent["controller"],
            "adapter_sha256": {
                "adapter_config.json": "a" * 64,
                "adapter_model.safetensors": "b" * 64,
            },
            "checkpoint_record": "fit/training.json",
            "adapter_directory": "fit/adapter",
        }
        report = decision(quality, context, collection, wall)
        report["spec_sha256"] = "spec-pin"
        support = {
            "config": parent,
            "parent_sources": parent_rows,
            "quality": quality,
            "context": context,
            "collection": collection,
            "wall": wall,
            "verdict": report,
            "spec": spec,
            "spec_digest": digest(spec),
            "spec_sha256": "spec-pin",
            "checkpoint": {
                "complete": True,
                "epoch": epoch,
                "sources": 100,
                "adapter_sha256": spec["adapter_sha256"],
            },
        }
        messages = b"".join(
            json.dumps(r, ensure_ascii=False).encode() + b"\n" for r in rows
        )
        message_pin = hashlib.sha256(messages).hexdigest()
        cfg = copy.deepcopy(parent)
        cfg.update(
            job="g3",
            variant="G3",
            fit_arm="G3",
            epochs=1,
            learning_rate=5e-5,
            source_ids=[r["id"] for r in rows],
            excluded_ancestry=[],
            messages_sha256=message_pin,
            g1_support=support,
            probe_ids=parent["excluded_ancestry"],
            launch_cutoff=CUTOFF,
            g3_manifest={
                "sources": 1547,
                "kinds": {"gold": 1545, "program": 2},
                "masked_fraction": 0.3,
                "messages_sha256": message_pin,
                "g3_frozen": True,
                "g1_eligible": False,
            },
            g3_projection={
                "training_seconds": 35000,
                "segment_overhead_seconds": 4000,
                "public_evaluation_seconds": 4000,
                "segments": 2,
                "messages_sha256": message_pin,
                "parent_fingerprint": fingerprint(parent),
                "input_pins": {"timing.json": "timing-pin"},
            },
        )
        return cfg, rows, messages

    def test_passed_either_epoch_warms_once_with_half_lr_and_same_optimizer_recipe(
        self,
    ):
        for epoch in (1, 2):
            cfg, rows, _ = self.fixture(epoch)
            result = fit_recipe(cfg, rows)
            self.assertEqual(result["epochs"], 1)
            self.assertEqual(result["schedule_total_updates"], 97)
            for key, value in (
                ("learning_rate", 1e-4),
                ("epochs", 2),
                ("gradient_accumulation", 1),
                ("rank", 32),
            ):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    recipe({**cfg, key: value}, rows)

    def test_early_gate_is_insufficient_and_source_checkpoint_must_match(self):
        cfg, rows, _ = self.fixture()
        changes = [
            lambda s: s["quality"]["panels"]["H150"].update(score=59.99),
            lambda s: s["quality"]["panels"]["A152"].update(score=34.39),
            lambda s: s["quality"]["panels"]["A152"].update(execution_errors=1),
            lambda s: s["checkpoint"].update(epoch=2),
            lambda s: s["checkpoint"].update(sources=99),
            lambda s: s["spec"].update(alpha=0.5),
        ]
        for change in changes:
            candidate = copy.deepcopy(cfg)
            change(candidate["g1_support"])
            with self.assertRaises(ValueError):
                recipe(candidate, rows)

    def test_every_guard_and_public_run_count_towards_twelve_hours(self):
        cfg, rows, _ = self.fixture()
        cfg["g3_projection"]["public_evaluation_seconds"] = 4201
        with self.assertRaisesRegex(ValueError, "fit12h"):
            recipe(cfg, rows)
        cfg, rows, _ = self.fixture()
        cfg["g3_projection"]["parent_fingerprint"] = "changed"
        with self.assertRaisesRegex(ValueError, "fit12h"):
            recipe(cfg, rows)
        with self.assertRaisesRegex(ValueError, "full G3 epoch"):
            locate_parent("missing", {"next_position": {"epoch": 1, "cursor": 0}}, cfg)

    def test_g3_probe_is_training_diagnostic_and_cannot_claim_g1_pass(self):
        cfg, rows, _ = self.fixture()
        cfg["hard_wall_seconds"] = 6000
        prior = {
            "next_position": {"epoch": 0, "cursor": 800},
            "sources_seen": 800,
            "charged_seconds": 35000,
        }
        order = source_order(len(rows), 0)
        steps = [
            {"source": cfg["source_ids"][i], "position": p, "epoch": 1}
            for p, i in enumerate(order[800:], 800)
        ]
        state = {
            "fingerprint": fingerprint(cfg),
            "epoch": 0,
            "cursor": len(rows),
            "sources_seen": len(rows),
            "loss_guard_stop": False,
        }
        training = {
            "source_config": cfg,
            "guard": state,
            "epoch": 1,
            "complete": True,
            "next_position": {"epoch": 1, "cursor": 0},
            "segment_sources": len(steps),
        }
        plan = {"job": "g3", "hard_wall_seconds": 6000, "continuation": prior}
        q = {
            "complete": True,
            "expected": 20,
            "score": 30,
            "timeouts": 4,
            "execution_errors": 0,
        }
        col, wall = (
            {"job": "g3", "gpu_hours_actual": 1.0},
            {"hard_budget_seconds": 6000, "elapsed_seconds": 3500},
        )
        result = boundary(plan, cfg, training, steps, q, col, wall)
        self.assertTrue(result["g3_training_complete"])
        self.assertFalse(result["g1_pass"])
        self.assertFalse(result["requires_epoch_gate"])
        self.assertFalse(result["continuation_eligible"])
        self.assertEqual(result["probe_scope"], "training_diagnostic")
        col["gpu_hours_actual"] = 1.5
        result = boundary(plan, cfg, training, steps, q, col, wall)
        self.assertEqual(result["guard_status"], "BUDGET_STOP")
        self.assertFalse(result["g3_training_complete"])

    def test_s3_final_set_keeps_synthetic_rows_and_cutoff_only_blocks_new_launch(self):
        rows = [
            {"id": "gold", "kind": "gold"},
            {"id": "I06", "kind": "program"},
            {"id": "I07", "kind": "program"},
        ]
        self.assertEqual(final_rows(rows, "S3"), rows)
        plan, cfg = {"phase": "G3"}, {"launch_cutoff": CUTOFF}
        with self.assertRaisesRegex(ValueError, "cutoff"):
            validate_start(plan, cfg, now=datetime.fromisoformat(CUTOFF))
        validate_start(
            {**plan, "continuation": {}}, cfg, now=datetime.fromisoformat(CUTOFF)
        )

    def test_preparation_binds_saved_epoch_verdict_and_preserves_candidate(self):
        cfg, rows, messages = self.fixture()
        support = cfg["g1_support"]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = Path(__file__).resolve().parents[1]

            def write(path, value):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(value))

            for name in (
                "v20_g0_worker",
                "v2010_g3",
                "v2010_epoch",
                "v2010_stable",
                "v2010_runtime",
                "v208_g1_eval_worker",
            ):
                target = root / "scripts" / (name + ".py")
                target.parent.mkdir(exist_ok=True)
                target.write_bytes((repo / "scripts" / target.name).read_bytes())
            raw_files = {
                "bundle/config.json": json.dumps(support["config"]).encode(),
                "bundle/messages.jsonl": b"".join(
                    json.dumps(r).encode() + b"\n" for r in support["parent_sources"]
                ),
                "bundle/evaluation/config.json": json.dumps(
                    {"panels": {"h20": cfg["probe_ids"]}}
                ).encode(),
                "g1-evaluation/remove.json": b"{}",
            }
            plan = {
                "job": "fit",
                "phase": "G1",
                "model": cfg["model"],
                "packages": {},
                "template_sha256": "template",
                "files": {
                    k: base64.b64encode(v).decode() for k, v in raw_files.items()
                },
                "pins": {
                    k: hashlib.sha256(v).hexdigest() for k, v in raw_files.items()
                },
            }
            parent = root / "kaggle/jobs/fit/plan.local.json"
            write(parent, plan)
            collected, guard, evaluation, verdict, candidate = [
                root / k
                for k in ("collected", "guard", "evaluation", "verdict", "candidate")
            ]
            write(
                collected / "input-provenance.json",
                {"job": "fit", "plan_sha256": sha(parent), "file_pins": plan["pins"]},
            )
            write(
                collected / "fit/training.json",
                {
                    **support["checkpoint"],
                    "source_config": support["config"],
                },
            )
            write(
                collected / "collection.json",
                {
                    "cap_pass": True,
                    "files_sha256": {
                        "fit/training.json": sha(collected / "fit/training.json")
                    },
                },
            )
            write(guard / "report.json", {"charged_seconds": 18000})
            spec = copy.deepcopy(support["spec"])
            spec.update(
                training_provenance_sha256=sha(collected / "input-provenance.json"),
                checkpoint_record_sha256=sha(collected / "fit/training.json"),
            )
            write(evaluation / "g1-spec.json", spec)
            write(
                evaluation / "input-provenance.json",
                {"spec_sha256": sha(evaluation / "g1-spec.json")},
            )
            write(evaluation / "wall-result.json", support["wall"])
            collection = dict(
                support["collection"],
                cap_pass=True,
                files_sha256={"g1-spec.json": sha(evaluation / "g1-spec.json")},
            )
            write(evaluation / "collection.json", collection)
            for name, value in (
                ("context.json", support["context"]),
                ("quality/report.json", support["quality"]),
                ("wall.json", support["wall"]),
                ("collection.json", collection),
            ):
                write(verdict / name, value)
            report = dict(
                support["verdict"],
                parent_plan_sha256=sha(parent),
                guard_report_sha256=sha(guard / "report.json"),
                quality_sha256=sha(verdict / "quality/report.json"),
                context_sha256=sha(verdict / "context.json"),
                spec_sha256=sha(evaluation / "g1-spec.json"),
            )
            write(verdict / "report.json", report)
            write(
                candidate / "manifest.json", {**cfg["g3_manifest"], "g3_frozen": False}
            )
            (candidate / "messages.jsonl").write_bytes(messages)
            write(root / "timing.json", {"measured": True})
            forecast = {
                **cfg["g3_projection"],
                "input_pins": {"timing.json": sha(root / "timing.json")},
            }
            projection = root / "projection.json"
            write(projection, forecast)
            output = root / "kaggle/jobs/g3"
            args = (
                root,
                parent,
                collected,
                guard,
                evaluation,
                verdict,
                candidate,
                projection,
                output,
            )
            preflight = prepare(*args)
            new = json.loads((output / "plan.local.json").read_text())
            saved = json.loads(base64.b64decode(new["files"]["bundle/config.json"]))
            self.assertTrue(preflight["heldout_reused_for_final_training"])
            self.assertFalse(preflight["clean_heldout_evaluation_available"])
            self.assertEqual(saved["g1_support"]["spec"], spec)
            self.assertEqual(recipe(saved, rows)["epochs"], 1)
            self.assertFalse(any(k.startswith("g1-evaluation/") for k in new["files"]))
            self.assertEqual((candidate / "messages.jsonl").read_bytes(), messages)
            self.assertFalse(
                json.loads((candidate / "manifest.json").read_text())["g3_frozen"]
            )
            with self.assertRaisesRegex(ValueError, "overwrite"):
                prepare(*args)
            report["g1_pass"] = False
            write(verdict / "report.json", report)
            with self.assertRaisesRegex(ValueError, "passing S-arm"):
                prepare(*args[:-1], root / "forbidden")

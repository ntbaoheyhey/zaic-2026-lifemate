import base64
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v2010_epoch import decision, prepare, resume_contract, score
from v2010_runtime import locate_parent
from v2010_score import prepare_resume
from v2010_stable import GUARD, fingerprint, sha


class EpochGateTests(unittest.TestCase):
    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def fixture(self):
        quality = {
            "status": "PASS",
            "public_candidate": True,
            "panels": {
                "H150": {"complete": True, "score": 60.0, "execution_errors": 0},
                "A152": {"complete": True, "score": 35.0, "execution_errors": 0},
            },
        }
        context = {
            "arm": "S1",
            "epoch": 1,
            "guard_status": "CONTINUE",
            "parent_job": "fit",
            "evaluation_job": "eval",
            "evaluation_cap_seconds": 7200,
            "prior_charged_seconds": 18000,
        }
        collection = {"job": "eval", "gpu_hours_actual": 1.0}
        wall = {"hard_budget_seconds": 7200, "elapsed_seconds": 3500.0}
        return quality, context, collection, wall

    def test_fixed_early_gate_is_separate_from_full_g1_gate(self):
        quality, context, collection, wall = self.fixture()
        result = decision(quality, context, collection, wall)
        self.assertTrue(result["g1_pass"])
        self.assertEqual(result["charged_seconds"], 21600)
        self.assertTrue(result["continuation_eligible"])
        quality.update(status="FAIL", public_candidate=False)
        quality["panels"]["H150"]["score"] = 45
        quality["panels"]["A152"]["score"] = 10
        result = decision(quality, context, collection, wall)
        self.assertTrue(result["continuation_eligible"])
        self.assertFalse(result["g1_pass"])
        quality["panels"]["H150"]["score"] = 44.99
        self.assertEqual(
            decision(quality, context, collection, wall)["epoch_gate_status"], "STOP"
        )

    def test_audio_errors_partial_panels_and_arm_cost_stop_continuation(self):
        quality, context, collection, wall = self.fixture()
        for panel in ("H150", "A152"):
            changed = copy.deepcopy(quality)
            changed["panels"][panel]["complete"] = False
            self.assertEqual(
                decision(changed, context, collection, wall)["epoch_gate_status"],
                "INCOMPLETE_STOP",
            )
        quality["panels"]["A152"]["execution_errors"] = 1
        self.assertFalse(
            decision(quality, context, collection, wall)["continuation_eligible"]
        )
        quality, context, collection, wall = self.fixture()
        context["prior_charged_seconds"] = 42500
        self.assertEqual(
            decision(quality, context, collection, wall)["epoch_gate_status"],
            "BUDGET_STOP",
        )
        context["prior_charged_seconds"] = 18000
        context["epoch"] = 2
        self.assertFalse(
            decision(quality, context, collection, wall)["continuation_eligible"]
        )
        self.assertTrue(decision(quality, context, collection, wall)["g1_pass"])

    def test_saved_epoch_gate_is_recomputed_without_repeating_rollouts(self):
        quality, context, collection, wall = self.fixture()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            verdict, guard = root / "verdict", root / "guard"
            (verdict / "quality").mkdir(parents=True)
            guard.mkdir()
            parent = root / "parent.json"
            parent.write_text("{}")
            (guard / "report.json").write_text("{}")
            for name, value in (
                ("quality/report.json", quality),
                ("context.json", context),
                ("collection.json", collection),
                ("wall.json", wall),
            ):
                (verdict / name).write_text(json.dumps(value))
            report = decision(quality, context, collection, wall)
            report.update(
                parent_plan_sha256=sha(parent),
                guard_report_sha256=sha(guard / "report.json"),
                quality_sha256=sha(verdict / "quality/report.json"),
                context_sha256=sha(verdict / "context.json"),
            )
            (verdict / "report.json").write_text(json.dumps(report))
            result = resume_contract(parent, guard, verdict)
            self.assertEqual(result["epoch_one_gate"], "CONTINUE")
            self.assertEqual(result["remaining_seconds"], 21600)
            collection["gpu_hours_actual"] = 5
            (verdict / "collection.json").write_text(json.dumps(collection))
            with self.assertRaisesRegex(ValueError, "budget"):
                resume_contract(parent, guard, verdict)

    def test_remote_runtime_rejects_epoch_two_without_full_gate(self):
        for contract in (
            {"next_position": {"epoch": 1, "cursor": 0}},
            {
                "next_position": {"epoch": 1, "cursor": 800},
                "epoch_one_gate": "STOP",
                "epoch_gate_sha256": "a" * 64,
            },
        ):
            with self.assertRaisesRegex(ValueError, "full local held-out"):
                locate_parent("missing", contract, {})

    def test_sealed_epoch_evaluation_to_resume_keeps_adapter_cursor_and_cost(self):
        quality, _context, collection, wall = self.fixture()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = Path(__file__).resolve().parents[1]
            for name in (
                "v20_g0_worker.py",
                "v20_g1_evaluate.py",
                "v208_merge_probe.py",
                "v208_g1_eval_worker.py",
                "v2010_runtime.py",
                "v2010_stable.py",
            ):
                target = root / "scripts" / name
                target.parent.mkdir(exist_ok=True)
                target.write_bytes((repo / "scripts" / name).read_bytes())
            cfg = {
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
                "source_ids": ["clean"],
                "excluded_ancestry": ["heldout"],
                "messages_sha256": "fixture",
                "controller": {
                    "timeout": 30,
                    "fewshot_token_budget": 0,
                },
            }
            files = {
                "bundle/config.json": json.dumps(cfg).encode(),
                "bundle/messages.jsonl": b'{"id":"clean"}\n',
            }
            plan = {
                "job": "fit",
                "phase": "G1",
                "stability_segment": True,
                "model": cfg["model"],
                "packages": {},
                "template_sha256": "fixture",
                "hard_wall_seconds": 12600,
                "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
                "pins": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
            }
            parent = root / "kaggle/jobs/fit/plan.local.json"
            self.write(parent, plan)
            retained = root / "retained"
            self.write(
                retained / "input-provenance.json",
                {
                    "job": "fit",
                    "file_pins": plan["pins"],
                    "plan_sha256": sha(parent),
                    "base_pins": {},
                },
            )
            training = {
                "epoch": 1,
                "complete": True,
                "skipped_steps": 0,
                "adapter_sha256": {
                    "adapter_config.json": "config-pin",
                    "adapter_model.safetensors": "weight-pin",
                },
            }
            self.write(retained / "fit/training.json", training)
            self.write(
                retained / "fit/resume-receipt.json",
                {
                    "fingerprint": fingerprint(cfg),
                    "next_position": {"epoch": 1, "cursor": 0},
                },
            )
            bundle = root / "outputs/handoff/v20/g1-evaluation-input-02"
            self.write(bundle / "manifest.json", {"files_sha256": {}})
            asr = root / "models/v7-b-asr2-fp16-01"
            self.write(asr / "config.json", {})
            self.write(
                asr / "run.json",
                {
                    "training_completed": True,
                    "files_sha256": {"config.json": sha(asr / "config.json")},
                },
            )
            guard = root / "guard"
            self.write(guard / "h20.json", {"complete": True, "score": 30})
            boundary = {
                "job": "fit",
                "arm": "S1",
                "epoch": 1,
                "epoch_complete": True,
                "guard_status": "CONTINUE",
                "continuation_eligible": False,
                "sources_seen": 1,
                "next_position": {"epoch": 1, "cursor": 0},
                "plan_sha256": sha(parent),
                "quality_sha256": sha(guard / "h20.json"),
                "receipt_sha256": sha(retained / "fit/resume-receipt.json"),
                "charged_seconds": 18000,
                "remaining_seconds": 25200,
            }
            self.write(guard / "report.json", boundary)
            evaluation = root / "kaggle/jobs/eval"
            with patch("v208_prepare_g1_eval.evaluation_rows"):
                preflight = prepare(
                    root,
                    parent,
                    retained,
                    guard,
                    evaluation,
                    evaluation_bundle=bundle,
                )
            eval_plan = json.loads((evaluation / "plan.local.json").read_text())
            self.assertEqual(preflight["authorization"], eval_plan["authorization"])
            self.assertEqual(eval_plan["authorization"], "USER-APPROVED v20.10")
            self.assertNotIn("bundle/messages.jsonl", eval_plan["files"])
            measured = root / "measured"
            measured.mkdir()
            spec = base64.b64decode(eval_plan["files"]["spec.json"])
            (measured / "g1-spec.json").write_bytes(spec)
            self.assertEqual(
                json.loads(spec)["adapter_sha256"], training["adapter_sha256"]
            )
            self.assertEqual(json.loads(spec)["adapter_directory"], "fit/adapter")
            wall["hard_budget_seconds"] = preflight["hard_wall_seconds"]
            self.write(measured / "wall-result.json", wall)
            self.write(measured / "collection.json", collection)
            self.write(
                measured / "input-provenance.json",
                {
                    "job": "eval",
                    "parent_job": "fit",
                    "file_pins": eval_plan["pins"],
                    "plan_sha256": sha(evaluation / "plan.local.json"),
                    "spec_sha256": sha(measured / "g1-spec.json"),
                },
            )
            verdict = root / "epoch-verdict"

            def measured_quality(*args):
                self.assertEqual(args[1], bundle)
                self.write(args[-1] / "report.json", quality)
                return quality

            with patch("v20_score_g1.score", measured_quality):
                result = score(
                    parent,
                    guard,
                    evaluation,
                    measured,
                    root,
                    verdict,
                    evaluation_bundle=bundle,
                )
            self.assertTrue(result["continuation_eligible"])
            with self.assertRaisesRegex(ValueError, "epoch gate"):
                prepare_resume(root, parent, guard, root / "forbidden")
            resumed = root / "kaggle/jobs/epoch2"
            prepare_resume(root, parent, guard, resumed, epoch_verdict=verdict)
            resumed_plan = json.loads((resumed / "plan.local.json").read_text())
            contract = resumed_plan["continuation"]
            self.assertEqual(contract["charged_seconds"], 21600)
            self.assertEqual(contract["next_position"], {"epoch": 1, "cursor": 0})
            self.assertEqual(contract["receipt_sha256"], boundary["receipt_sha256"])
            self.assertEqual(contract["epoch_one_gate"], "CONTINUE")
            self.assertEqual(
                contract["epoch_gate_sha256"], sha(verdict / "report.json")
            )

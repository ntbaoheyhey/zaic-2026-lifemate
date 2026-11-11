import base64
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v20_train_core import fit_recipe
from v208_g3_fit import digest, prepare, recipe, run


class G3TrainSaveTests(unittest.TestCase):
    def setUp(self):
        self.parent = {
            "job": "g1",
            "authorization": "USER-APPROVED v20.8",
            "fit_arm": "G1-B",
            "variant": "G1",
            "parallelism": "single",
            "supervision": "all",
            "compact_json": False,
            "epochs": 3,
            "rank": 64,
            "learning_rate": 2e-4,
            "lora_input_autocast": True,
            "hard_wall_seconds": 43200,
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "source_ids": [f"parent-{i}" for i in range(3267)],
            "excluded_ancestry": ["gold-0"],
            "epoch_one_gate": {
                "h150_minimum": 45,
                "a152_execution_errors_maximum": 0,
                "scoring": "local-only",
                "stop_after_epoch": 1,
            },
        }
        self.rows = [
            {"id": f"gold-{i}", "kind": "gold", "function_masked": i < 465}
            for i in range(1545)
        ] + [{"id": f"program-{i}", "kind": "program"} for i in range(5)]
        self.manifest = {
            "sources": 1550,
            "kinds": {"gold": 1545, "program": 5},
            "g3_frozen": True,
            "g1_eligible": False,
            "masked_fraction": 0.3,
        }
        self.checkpoint = {
            "epoch": 1,
            "sources": 3267,
            "complete": True,
            "adapter_sha256": {"adapter": "fixture"},
        }
        self.spec = {
            "checkpoint_complete": True,
            "adapter_sha256": self.checkpoint["adapter_sha256"],
            "alpha": 1,
        }
        self.report = {
            "status": "PASS",
            "g3_recipe_eligible": True,
            "spec_sha256": "a" * 64,
            "alpha": 1,
            "panels": {
                name: {"complete": True, "execution_errors": 0, "score": score}
                for name, score in (("H150", 60), ("A152", 34.393463))
            },
        }
        self.config = copy.deepcopy(self.parent)
        self.config.pop("epoch_one_gate")
        self.config.update(
            job="g3",
            fit_arm="G3",
            variant="G3",
            excluded_ancestry=[],
            source_ids=[row["id"] for row in self.rows],
            g3_manifest=self.manifest,
            projected_train_seconds=36000,
            g1_support={
                "config": self.parent,
                "report": self.report,
                "spec": self.spec,
                "checkpoint": self.checkpoint,
                "spec_sha256": "a" * 64,
                "spec_digest": digest(json.dumps(self.spec, sort_keys=True).encode()),
                "report_digest": digest(
                    json.dumps(self.report, sort_keys=True).encode()
                ),
            },
        )

    def test_same_recipe_keeps_schedule_and_all_source_coverage(self):
        self.assertEqual(
            fit_recipe(self.config, self.rows),
            {"epochs": 3, "stop_loss": None, "epoch_checkpoints": True},
        )
        self.assertIn("gold-0", self.config["source_ids"])
        for key, value in (
            ("learning_rate", 4e-4),
            ("rank", 32),
            ("epochs", 1),
            ("hard_wall_seconds", 43201),
            ("resume_directory", "prefix"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                recipe(dict(self.config, **{key: value}), self.rows)
        with self.assertRaises(ValueError):
            recipe(self.config, self.rows[:-1])

    def test_fallback_incomplete_or_failed_g1_cannot_enable_g3(self):
        for panel, key, value in (
            ("H150", "score", 59.999),
            ("A152", "score", 34.39),
            ("A152", "execution_errors", 1),
            ("H150", "complete", False),
            ("H150", "score", float("nan")),
        ):
            cfg = copy.deepcopy(self.config)
            cfg["g1_support"]["report"]["panels"][panel][key] = value
            with self.subTest(panel=panel, key=key), self.assertRaises(ValueError):
                recipe(cfg, self.rows)
        for key, value in (("epoch", 2), ("sources", 3266), ("complete", False)):
            cfg = copy.deepcopy(self.config)
            cfg["g1_support"]["checkpoint"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                recipe(cfg, self.rows)

    def fixture(self, root):
        stage, work = root / "stage", root / "work"
        (stage / "bundle").mkdir(parents=True)
        work.mkdir()
        (stage / "bundle/config.json").write_text(json.dumps(self.config))
        (stage / "bundle/messages.jsonl").write_text(
            "".join(json.dumps(x) + "\n" for x in self.rows)
        )
        plan = {
            "phase": "G3",
            "job": "g3",
            "hard_wall_seconds": 43200,
            "training_seconds": 39600,
        }
        return stage, work, plan

    def write_training(self, work, *, sources=1550):
        adapter = work / "fit/adapter"
        adapter.mkdir(parents=True)
        pins = {}
        for name in ("adapter_config.json", "adapter_model.safetensors"):
            (adapter / name).write_bytes(b"fixture")
            pins[name] = digest(b"fixture")
        (work / "fit/training.json").write_text(
            json.dumps(
                {
                    "source_config": self.config,
                    "epochs": [{"epoch": 1, "sources": sources}],
                    "attempts": sources,
                    "status": "epoch-limit",
                    "skipped_steps": 7,
                    "adapter_sha256": pins,
                }
            )
        )

    def test_full_training_budget_saves_checkpoint_without_contaminated_eval(self):
        with tempfile.TemporaryDirectory() as directory:
            stage, work, plan = self.fixture(Path(directory))
            with (
                patch("v208_g3_fit.time.monotonic", return_value=0),
                patch(
                    "v208_fit.bounded",
                    side_effect=lambda *args: self.write_training(work),
                ) as bounded,
            ):
                result = run(stage, work, plan, 43200, {})
            self.assertTrue(result["training_complete"])
            self.assertFalse(result["heldout_evaluation_run"])
            self.assertFalse(result["promotion"])
            self.assertEqual(bounded.call_args.args[0][-1], "39600")
            self.assertEqual(bounded.call_args.args[2]["CUDA_VISIBLE_DEVICES"], "0")
            self.assertFalse((work / "H150.jsonl").exists())
            self.assertFalse((work / "A152.jsonl").exists())

    def test_short_budget_never_starts_and_partial_training_never_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            stage, work, plan = self.fixture(Path(directory))
            with (
                patch("v208_g3_fit.time.monotonic", return_value=0),
                patch("v208_fit.bounded") as bounded,
            ):
                with self.assertRaises(RuntimeError):
                    run(stage, work, plan, 36599, {})
                bounded.assert_not_called()
            with (
                patch("v208_g3_fit.time.monotonic", return_value=0),
                patch(
                    "v208_fit.bounded",
                    side_effect=lambda *args: self.write_training(work, sources=1549),
                ),
            ):
                result = run(stage, work, plan, 43200, {})
            self.assertEqual(result["status"], "INCOMPLETE_STOP")

    def test_preparation_binds_real_receipts_and_drops_heldout_input_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write = lambda path, obj: path.write_text(json.dumps(obj))
            row_bytes = lambda rows: b"".join(
                json.dumps(x).encode() + b"\n" for x in rows
            )
            files = {
                "bundle/config.json": json.dumps(self.parent).encode(),
                "g1-evaluation/H150.jsonl": b"heldout-input-fixture",
            }
            parent = {
                "phase": "G1",
                "job": "g1",
                "model": self.parent["model"],
                "template_sha256": "template",
                "packages": {},
                "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
                "pins": {k: digest(v) for k, v in files.items()},
            }
            plan_path = root / "parent.json"
            write(plan_path, parent)
            collected, evaluation, verdict, candidate = [
                root / x for x in ("collected", "evaluation", "verdict", "candidate")
            ]
            for folder in (collected, evaluation, verdict, candidate):
                folder.mkdir()
            write(collected / "checkpoint.json", self.checkpoint)
            provenance = {
                "job": "g1",
                "plan_sha256": digest(plan_path.read_bytes()),
                "file_pins": parent["pins"],
            }
            write(collected / "input-provenance.json", provenance)
            spec = dict(
                self.spec,
                job="g1",
                checkpoint_record="checkpoint.json",
                checkpoint_record_sha256=digest(
                    (collected / "checkpoint.json").read_bytes()
                ),
                training_provenance_sha256=digest(
                    (collected / "input-provenance.json").read_bytes()
                ),
            )
            write(evaluation / "g1-spec.json", spec)
            spec_hash = digest((evaluation / "g1-spec.json").read_bytes())
            write(
                evaluation / "input-provenance.json",
                {"spec_sha256": spec_hash, "training": False},
            )
            self.report["panels"]["H150"]["details"] = [{"never_upload": "local-only"}]
            write(verdict / "report.json", dict(self.report, spec_sha256=spec_hash))
            for folder in (collected, evaluation):
                pins = {p.name: digest(p.read_bytes()) for p in folder.iterdir()}
                write(
                    folder / "collection.json",
                    {"cap_pass": True, "gpu_hours_actual": 3, "files_sha256": pins},
                )
            messages = row_bytes(self.rows)
            (candidate / "messages.jsonl").write_bytes(messages)
            write(
                candidate / "manifest.json",
                dict(self.manifest, g3_frozen=False, messages_sha256=digest(messages)),
            )
            (candidate / "G0-B-lengths.jsonl").write_bytes(b"lengths-fixture")
            forecast = root / "projection.json"
            write(
                forecast,
                {
                    "selected_training_hours": 10,
                    "input_pins": {"lengths": digest(b"lengths-fixture")},
                },
            )
            (root / "scripts").mkdir()
            for name in ("v208_g3_fit.py", "v208_lr_full.py", "v20_g0_worker.py"):
                (root / "scripts" / name).write_text("# fixture\n")
            args = (
                root,
                plan_path,
                collected,
                evaluation,
                verdict,
                candidate,
                forecast,
                root / "new-g3",
            )
            with patch("v208_prepare.seal", return_value={}) as seal:
                result = prepare(*args)
                self.assertTrue(result["g1_pass_verified"])
                self.assertFalse(result["launch_authorized"])
                new = seal.call_args.args[0]
                self.assertEqual(new["phase"], "G3")
                new_config = base64.b64decode(new["files"]["bundle/config.json"])
                self.assertNotIn(b"never_upload", new_config)
                self.assertNotIn("g1-evaluation/H150.jsonl", new["files"])
                self.assertEqual(
                    base64.b64decode(new["files"]["bundle/messages.jsonl"]), messages
                )
            (collected / "checkpoint.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "collection changed"):
                prepare(*args)

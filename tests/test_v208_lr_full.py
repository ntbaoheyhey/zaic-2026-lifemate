import base64
import copy
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v208_fit import approved_recipe
from v208_lr_full import digest, prepare, source_digest
from v208_lr_pilot import AUTHORIZATION
from v208_score_lr import pilot_verdict, score


class LowerRateFullFitTests(unittest.TestCase):
    def setUp(self):
        self.ids = [f"source-{i}" for i in range(3267)]
        self.rows = [{"id": sid} for sid in self.ids]
        self.order = self.ids.copy()
        random.Random(2026).shuffle(self.order)
        self.steps = [
            {"source": sid, "loss": 2.0, "epoch": 1, "attempt": i}
            for i, sid in enumerate(self.order[:1600], 1)
        ]
        self.baseline = [dict(row, loss=4.0) for row in self.steps]
        self.panel = {
            "complete": True,
            "score": 50,
            "execution_errors": 0,
            "timeouts": 0,
        }
        self.report = pilot_verdict(
            self.order[:1600], self.steps, self.baseline, self.panel, 3.9, 14000
        )
        self.report.update(job="pilot", plan_sha256="a" * 64)
        self.config = {
            "job": "baseline",
            "authorization": "USER-APPROVED v20.8",
            "fit_arm": "G1-B",
            "variant": "G1",
            "parallelism": "single",
            "supervision": "all",
            "compact_json": False,
            "epochs": 3,
            "rank": 64,
            "learning_rate": 5e-5,
            "lora_input_autocast": True,
            "hard_wall_seconds": 43200,
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "source_ids": self.ids,
            "excluded_ancestry": ["heldout"],
            "epoch_one_gate": {
                "h150_minimum": 45,
                "a152_execution_errors_maximum": 0,
                "scoring": "local-only",
                "stop_after_epoch": 1,
            },
            "pilot_support": {
                "pilot_plan_sha256": "a" * 64,
                "pilot_report_sha256": "b" * 64,
                "full_source_ids_sha256": source_digest(self.ids),
                "report": self.report,
            },
        }

    def test_pass_keeps_complete_coverage_schedule_and_epoch_stop(self):
        result = approved_recipe(self.config, self.rows)
        self.assertEqual(
            result, {"epochs": 3, "stop_loss": None, "epoch_checkpoints": True}
        )
        self.assertFalse(self.config["pilot_support"]["report"]["g1_pass"])
        for key, value in (
            ("resume_directory", "prefix"),
            ("hard_wall_seconds", 43201),
            ("source_ids", self.ids[:-1]),
            ("learning_rate", 1e-5),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                approved_recipe(dict(self.config, **{key: value}), self.rows)

    def test_loss_only_or_incomplete_pilot_never_authorizes_full_fit(self):
        for key, value in (
            ("status", "FAIL"),
            ("full_fit_pilot_pass", False),
            ("training_sources", 1599),
            ("gpu_hours_actual", 4.01),
            ("wall_seconds", 14401),
            ("pilot_last200_mean_loss", 2.01),
            ("pilot_last200_mean_loss", float("nan")),
        ):
            config = copy.deepcopy(self.config)
            config["pilot_support"]["report"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                approved_recipe(config, self.rows)
        for key, value in (
            ("score", 49.9),
            ("execution_errors", 1),
            ("complete", False),
        ):
            config = copy.deepcopy(self.config)
            config["pilot_support"]["report"]["h50"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                approved_recipe(config, self.rows)

    def test_preparation_binds_saved_gate_and_preserves_original_full_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write = lambda path, obj: path.write_text(json.dumps(obj))
            encode = lambda obj: base64.b64encode(json.dumps(obj).encode()).decode()
            row_bytes = lambda rows: b"".join(
                json.dumps(r).encode() + b"\n" for r in rows
            )
            config = copy.deepcopy(self.config)
            config.pop("pilot_support")
            config["learning_rate"] = 2e-4
            messages = row_bytes(self.rows)
            parent = {
                "job": "baseline",
                "files": {
                    "bundle/config.json": encode(config),
                    "bundle/messages.jsonl": base64.b64encode(messages).decode(),
                },
                "pins": {},
            }
            parent_path = root / "kaggle/jobs/baseline/plan.local.json"
            parent_path.parent.mkdir(parents=True)
            write(parent_path, parent)
            pilot_config = dict(
                config,
                job="pilot",
                authorization=AUTHORIZATION,
                initiative="I13",
                fit_arm="I13-LR",
                variant="I13",
                learning_rate=5e-5,
                hard_wall_seconds=14400,
                parent_source_ids=self.ids,
                source_ids=self.order[:1600],
                baseline_parent_job="baseline",
                baseline_plan_sha256=digest(parent_path.read_bytes()),
            )
            pilot = {
                "job": "pilot",
                "model": {"fixture": True},
                "files": {
                    "bundle/config.json": encode(pilot_config),
                    "bundle/messages.jsonl": base64.b64encode(
                        row_bytes([{"id": x} for x in self.order[:1600]])
                    ).decode(),
                    "bundle/evaluation/config.json": encode(
                        {"panels": {"h50": ["heldout"]}}
                    ),
                },
                "pins": {},
            }
            pilot_path = root / "pilot.json"
            write(pilot_path, pilot)
            collected, verdict = root / "collected", root / "verdict"
            (collected / "fit").mkdir(parents=True)
            (collected / "probe").mkdir()
            baseline = root / "outputs/kaggle/baseline/collected/fit"
            baseline.mkdir(parents=True)
            write(
                baseline.parent / "input-provenance.json",
                {"base_pins": {"fixture": "base"}},
            )
            (baseline / "steps.jsonl").write_bytes(row_bytes(self.baseline))
            (collected / "fit/steps.jsonl").write_bytes(row_bytes(self.steps))
            write(
                collected / "fit/training.json",
                {"source_config": pilot_config, "attempts": 1600},
            )
            write(collected / "probe/h50.jsonl", {"fixture": True})
            write(
                collected / "wall-result.json",
                {"elapsed_seconds": 14000, "hard_budget_seconds": 14400},
            )
            write(
                collected / "input-provenance.json",
                {
                    "job": "pilot",
                    "plan_sha256": digest(pilot_path.read_bytes()),
                    "file_pins": {},
                    "base_pins": {"fixture": "base"},
                    "model": pilot["model"],
                },
            )
            pins = {
                str(p.relative_to(collected)): digest(p.read_bytes())
                for p in collected.rglob("*")
                if p.is_file()
            }
            write(
                collected / "collection.json",
                {"job": "pilot", "gpu_hours_actual": 3.9, "files_sha256": pins},
            )
            (root / "data/train").mkdir(parents=True)
            (root / "data/train/train.jsonl").write_bytes(
                row_bytes([{"id": "heldout"}])
            )
            with (
                patch("v208_score_lr.collect_panel", return_value={}),
                patch("v208_score_lr.load_runtime"),
                patch("v208_score_lr.tools_from_catalog"),
                patch("v208_score_lr.rollout_metric", return_value=self.panel),
            ):
                measured = score(root, pilot_path, collected, root / "data", verdict)
            self.assertEqual(measured["status"], "PASS")
            (root / "scripts").mkdir()
            for name in ("v208_lr_full.py", "v208_merge_probe.py", "v20_g0_worker.py"):
                (root / "scripts" / name).write_text("# fixture\n")
            with patch("v208_prepare.seal", return_value={}) as seal:
                result = prepare(
                    root, parent_path, pilot_path, collected, verdict, root / "new-job"
                )
                self.assertTrue(result["pilot_pass_verified"])
                plan = seal.call_args.args[0]
                self.assertEqual(
                    base64.b64decode(plan["files"]["bundle/messages.jsonl"]), messages
                )
                self.assertEqual(plan["inference_transform"], "untied-merge-cache-i10")
                full = json.loads(base64.b64decode(plan["files"]["bundle/config.json"]))
                self.assertEqual(full["learning_rate"], 5e-5)
                self.assertEqual(full["source_ids"], self.ids)
                self.assertEqual(full["epoch_one_gate"], config["epoch_one_gate"])
                self.assertNotIn("resume_directory", full)
                (collected / "fit/steps.jsonl").write_text("{}\n")
                seal.reset_mock()
                with self.assertRaisesRegex(ValueError, "evidence changed"):
                    prepare(
                        root,
                        parent_path,
                        pilot_path,
                        collected,
                        verdict,
                        root / "new-job",
                    )
                seal.assert_not_called()


if __name__ == "__main__":
    unittest.main()

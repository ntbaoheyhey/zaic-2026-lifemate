import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v208_continue import (
    continuation_contract,
    locate_parent,
    parent_receipt,
    prepare,
    sha,
)
from v208_fit import run_epochs
from v208_recover_gate import PARENT_FILES, score_recovered
from v208_score import continuation_decision


class G1ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.parent = self.root / "parent"
        self.parent.mkdir()
        self.verdict = self.root / "verdict"
        self.rule = {
            "h150_minimum": 45,
            "a152_execution_errors_maximum": 0,
            "scoring": "local-only",
            "stop_after_epoch": 1,
        }
        self.config = {
            "authorization": "USER-APPROVED v20.8",
            "fit_arm": "G1-B",
            "epochs": 3,
            "learning_rate": 2e-4,
            "hard_wall_seconds": 43200,
            "source_ids": ["train-only"],
            "epoch_one_gate": self.rule,
        }
        self.plan_path = self.root / "parent-plan.json"
        self.write(
            self.plan_path,
            {
                "job": "parent-job",
                "model": {},
                "pins": {},
                "files": {
                    "bundle/config.json": base64.b64encode(
                        json.dumps(self.config).encode()
                    ).decode()
                },
            },
        )
        self.write(
            self.parent / "input-provenance.json",
            {
                "job": "parent-job",
                "model": {},
                "file_pins": {},
                "plan_sha256": sha(self.plan_path),
                "base_pins": {},
            },
        )
        adapter = self.parent / "fit/adapter"
        adapter.mkdir(parents=True)
        for name in ("adapter_config.json", "adapter_model.safetensors"):
            (adapter / name).write_bytes(name.encode())
        (self.parent / "fit/optimizer.pt").write_bytes(b"optimizer-and-rng")
        self.pins = {p.name: sha(p) for p in adapter.iterdir()}
        self.write(
            self.parent / "fit/training.json",
            {
                "source_config": self.config,
                "epochs": [{"epoch": 1, "sources": 1}],
                "adapter_sha256": self.pins,
            },
        )
        self.spec = {
            "checkpoint_complete": True,
            "adapter_directory": "fit/epoch-001",
            "alpha": 1.0,
            "adapter_sha256": self.pins,
            "base_sha256": {},
        }
        self.write(self.parent / "epoch-001-spec.json", self.spec)
        self.boundary = {
            "epoch": 1,
            "rule": self.rule,
            "training_continued": False,
            "epoch_complete": True,
            "state": "AWAIT_LOCAL_EPOCH_ONE_GATE",
            "original_attempt_cap_seconds": 43200,
        }
        self.write(self.parent / "continuation-required.json", self.boundary)
        self.wall = {"elapsed_seconds": 18000, "hard_budget_seconds": 43200}
        self.write(self.parent / "wall-result.json", self.wall)
        self.write(
            self.parent / "collection.json",
            {"job": "parent-job", "gpu_hours_actual": 5},
        )
        self.quality = {
            "status": "RETURN_G0_BUG",
            "g3_recipe_eligible": False,
            "public_candidate": False,
            "panels": {
                "H150": {"complete": True, "score": 45, "execution_errors": 0},
                "A152": {"complete": True, "score": 34, "execution_errors": 0},
            },
        }
        self.record_decision()
        self.receipt_path = self.root / "resume-receipt.json"
        parent_receipt(self.parent, self.receipt_path)

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def record_decision(self):
        quality_path = self.verdict / "quality/report.json"
        self.write(quality_path, self.quality)
        decision = continuation_decision(
            self.quality, self.boundary, self.spec, self.wall, self.config, 5
        )
        decision.update(
            job="parent-job",
            plan_sha256=sha(self.plan_path),
            spec_sha256=sha(self.parent / "epoch-001-spec.json"),
            quality_report_sha256=sha(quality_path),
        )
        self.write(self.verdict / "report.json", decision)

    def contract(self):
        return continuation_contract(
            self.parent, self.plan_path, self.verdict, self.receipt_path
        )

    def test_verified_epoch_resume_preserves_budget_and_detects_optimizer_change(self):
        contract = self.contract()
        self.assertEqual(contract["remaining_seconds"], 25200)
        plan = {"continuation": contract, "hard_wall_seconds": 25200}
        self.assertEqual(locate_parent(self.root, plan), self.parent / "fit")
        (self.parent / "fit/optimizer.pt").write_bytes(b"different-state")
        with self.assertRaisesRegex(ValueError, "optimizer.pt"):
            locate_parent(self.root, plan)

    def test_failed_early_gate_cannot_be_overridden_by_saved_continue_flag(self):
        self.quality["panels"]["H150"]["score"] = 44.999
        self.record_decision()
        with self.assertRaisesRegex(ValueError, "forbids continuation"):
            self.contract()
        decision_path = self.verdict / "report.json"
        decision = json.loads(decision_path.read_text())
        decision.update(early_gate="CONTINUE", continuation_eligible=True)
        self.write(decision_path, decision)
        with self.assertRaisesRegex(ValueError, "decision changed"):
            self.contract()

    def test_budget_reset_and_unscored_adapter_are_rejected(self):
        contract = self.contract()
        with self.assertRaisesRegex(ValueError, "budget"):
            locate_parent(
                self.root, {"continuation": contract, "hard_wall_seconds": 43200}
            )
        self.spec["adapter_sha256"] = dict(
            self.pins, **{"adapter_model.safetensors": "0" * 64}
        )
        self.write(self.parent / "epoch-001-spec.json", self.spec)
        self.record_decision()
        with self.assertRaisesRegex(ValueError, "evaluated checkpoint"):
            self.contract()

    def test_prepared_notebook_keeps_parent_data_and_remaining_deadline(self):
        import zlib

        output = self.root / "continuation-job"
        report = prepare(
            Path(__file__).resolve().parents[1],
            self.parent,
            self.plan_path,
            self.verdict,
            self.receipt_path,
            output,
        )
        original = json.loads(self.plan_path.read_text())
        sealed = json.loads((output / "plan.local.json").read_text())
        self.assertEqual(sealed["model"], original["model"])
        self.assertEqual(sealed["hard_wall_seconds"], 25200)
        self.assertEqual(sealed["continuation"]["prior_charged_seconds"], 18000)
        self.assertFalse(report["launch_authorized"])
        self.assertEqual(
            base64.b64decode(sealed["files"]["scripts/v20_g1_evaluate.py"]),
            (
                Path(__file__).resolve().parents[1] / "scripts/v20_g1_evaluate.py"
            ).read_bytes(),
        )
        self.assertEqual(
            zlib.decompress((output / "input/fit-plan.zlib").read_bytes()),
            (output / "plan.local.json").read_bytes(),
        )
        config = json.loads(base64.b64decode(sealed["files"]["bundle/config.json"]))
        for name in ("source_ids", "epochs", "learning_rate", "epoch_one_gate"):
            self.assertEqual(config[name], self.config[name])
        notebook = json.loads((output / "kernel/notebook.ipynb").read_text())
        code = "".join(notebook["cells"][0]["source"])
        self.assertIn("25160-(time.monotonic()-started)", code)
        self.assertIn("'hard_budget_seconds':25200", code)
        compile(code, "prepared-notebook", "exec")
        with self.assertRaisesRegex(ValueError, "overwrite"):
            prepare(
                Path(__file__).resolve().parents[1],
                self.parent,
                self.plan_path,
                self.verdict,
                self.receipt_path,
                output,
            )

    def test_next_epochs_restore_state_without_repeating_epoch_one(self):
        stage, work = self.root / "stage", self.root / "work"
        self.write(stage / "bundle/config.json", self.config)
        self.write(work / "input-provenance.json", {"base_pins": {}})
        self.write(work / "approved-plan.json", {})
        plan = {"continuation": self.contract(), "hard_wall_seconds": 25200}
        epochs, resumed = [], []

        def train(command, log, env, deadline):
            config = json.loads((stage / "bundle/config.json").read_text())
            resumed.append(config["resume_directory"])
            epoch = len(resumed) + 1
            output = Path(command[command.index("--output") + 1])
            self.write(
                output / "training.json",
                {
                    "epochs": [{"epoch": epoch, "sources": 1}],
                },
            )

        with (
            patch("v208_continue.locate_parent", return_value=self.parent / "fit"),
            patch("v208_fit.bounded", train),
            patch(
                "v208_fit.evaluate_g1",
                side_effect=lambda *args: epochs.append(args[-1]),
            ),
            patch("v208_fit.time.monotonic", return_value=0),
        ):
            run_epochs(stage, work, plan, 25200, {})
        self.assertEqual(epochs, [2, 3])
        self.assertEqual(
            resumed, [str(self.parent / "fit"), str(work / "epoch-002/fit")]
        )
        self.assertFalse((work / "fit").exists())
        self.assertFalse((work / "continuation-required.json").exists())

    def test_incomplete_resume_epoch_does_not_start_the_next_one(self):
        stage, work = self.root / "stage", self.root / "work"
        self.write(stage / "bundle/config.json", self.config)
        self.write(work / "input-provenance.json", {"base_pins": {}})
        self.write(work / "approved-plan.json", {})
        plan = {"continuation": self.contract(), "hard_wall_seconds": 25200}
        calls = []

        def train(command, *args):
            calls.append(command)
            output = Path(command[command.index("--output") + 1])
            self.write(
                output / "training.json", {"epochs": [{"epoch": 2, "sources": 0}]}
            )

        with (
            patch("v208_continue.locate_parent", return_value=self.parent / "fit"),
            patch("v208_fit.bounded", train),
            patch("v208_fit.evaluate_g1"),
            patch("v208_fit.time.monotonic", return_value=0),
        ):
            run_epochs(stage, work, plan, 25200, {})
        self.assertEqual(len(calls), 1)
        self.assertFalse(
            json.loads((work / "epoch-002/epoch-result.json").read_text())[
                "epoch_complete"
            ]
        )

    def recover(self, *, h150=45, errors=0, hours=1.2, changed_adapter=False):
        # The original worker can fail during ASR staging before either file exists.
        (self.parent / "epoch-001-spec.json").unlink()
        (self.parent / "continuation-required.json").unlink()
        progress_path = self.parent / "fit/epoch-001/progress.json"
        self.write(
            progress_path,
            {
                "epoch": 1,
                "complete": True,
                "adapter_sha256": self.pins,
            },
        )
        self.spec.update(
            job="parent-job",
            checkpoint_record="fit/epoch-001/progress.json",
            checkpoint_record_sha256=sha(progress_path),
            training_provenance_sha256=sha(self.parent / "input-provenance.json"),
            inference_transform="untied-merge-cache-i10",
        )
        if changed_adapter:
            self.spec["adapter_sha256"] = dict(
                self.pins, **{"adapter_model.safetensors": "0" * 64}
            )
        evaluation = self.root / "standalone-evaluation"
        self.write(evaluation / "g1-spec.json", self.spec)
        eval_plan_path = self.root / "eval-plan.json"
        raw_spec = (evaluation / "g1-spec.json").read_bytes()
        self.write(
            eval_plan_path,
            {
                "job": "eval-job",
                "parent_job": "parent-job",
                "authorization": "USER-APPROVED v20.8",
                "training": False,
                "evaluation_labels_uploaded": False,
                "final_states_uploaded": False,
                "panels": {"H150": 150, "A152": 152},
                "hard_wall_seconds": 10800,
                "files": {"spec.json": base64.b64encode(raw_spec).decode()},
                "pins": {"spec.json": sha(evaluation / "g1-spec.json")},
            },
        )
        plan = json.loads(eval_plan_path.read_text())
        self.write(
            evaluation / "input-provenance.json",
            {
                "job": "eval-job",
                "parent_job": "parent-job",
                "plan_sha256": sha(eval_plan_path),
                "file_pins": plan["pins"],
                "spec_sha256": sha(evaluation / "g1-spec.json"),
                "training": False,
                "evaluation_labels_uploaded": False,
                "final_states_uploaded": False,
                "single_gpu_per_process": True,
            },
        )
        self.write(
            evaluation / "wall-result.json",
            {
                "elapsed_seconds": 3600,
                "hard_budget_seconds": 10800,
            },
        )
        self.write(
            evaluation / "collection.json",
            {"job": "eval-job", "gpu_hours_actual": hours},
        )
        self.quality["panels"]["H150"]["score"] = h150
        self.quality["panels"]["A152"]["execution_errors"] = errors
        self.recovered = self.root / "recovered"
        before = {name: sha(self.parent / name) for name in PARENT_FILES}

        def scored(*args):
            self.write(Path(args[-1]) / "report.json", self.quality)
            return self.quality

        with (
            patch("v208_recover_gate.prepare_spec", return_value=self.spec),
            patch("v208_recover_gate.score_g1", side_effect=scored),
        ):
            result = score_recovered(
                self.root,
                self.parent,
                self.root,
                self.plan_path,
                evaluation,
                eval_plan_path,
                self.recovered,
            )
        self.assertEqual(before, {n: sha(self.parent / n) for n in PARENT_FILES})
        self.assertFalse((self.parent / "epoch-001-spec.json").exists())
        self.assertFalse((self.parent / "continuation-required.json").exists())
        return result

    def recovered_contract(self):
        return continuation_contract(
            self.parent, self.plan_path, self.recovered, self.receipt_path
        )

    def test_recovery_charges_both_jobs_and_keeps_raw_parent_untouched(self):
        decision = self.recover()
        self.assertEqual(decision["charged_seconds"], 22320)
        self.assertEqual(decision["remaining_seconds"], 20880)
        self.assertTrue(decision["continuation_eligible"])
        contract = self.recovered_contract()
        self.assertEqual(contract["inference_transform"], "untied-merge-cache-i10")
        self.assertEqual(contract["remaining_seconds"], 20880)
        output = self.root / "recovered-continuation"
        prepare(
            Path(__file__).resolve().parents[1],
            self.parent,
            self.plan_path,
            self.recovered,
            self.receipt_path,
            output,
        )
        sealed = json.loads((output / "plan.local.json").read_text())
        self.assertEqual(sealed["hard_wall_seconds"], 20880)
        self.assertIn("scripts/v208_merge_probe.py", sealed["files"])

    def test_recovery_never_bypasses_failed_early_quality(self):
        decision = self.recover(h150=44.99)
        self.assertFalse(decision["continuation_eligible"])
        with self.assertRaisesRegex(ValueError, "forbids continuation"):
            self.recovered_contract()

    def test_recovery_never_bypasses_audio_execution_errors(self):
        self.assertFalse(self.recover(errors=1)["continuation_eligible"])

    def test_recovery_does_not_reset_exhausted_total_budget(self):
        self.wall["elapsed_seconds"] = 40000
        self.write(self.parent / "wall-result.json", self.wall)
        self.assertEqual(self.recover()["remaining_seconds"], 0)
        with self.assertRaisesRegex(ValueError, "forbids continuation"):
            self.recovered_contract()

    def test_recovery_rejects_another_checkpoint_and_changed_saved_evidence(self):
        with self.assertRaisesRegex(ValueError, "same complete epoch-one"):
            self.recover(changed_adapter=True)

    def test_recovered_parent_budget_changes_are_detected(self):
        self.recover()
        self.write(self.parent / "collection.json", {"gpu_hours_actual": 0})
        with self.assertRaisesRegex(ValueError, "parent evidence changed"):
            self.recovered_contract()


if __name__ == "__main__":
    unittest.main()

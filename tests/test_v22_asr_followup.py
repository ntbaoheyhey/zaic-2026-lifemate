import json
import tempfile
import unittest
from pathlib import Path

from v22_asr_followup import (
    QWEN_METADATA,
    commands,
    final_commands,
    prepare,
    prepare_qwen_metadata,
    require_completion,
    stage_qwen_metadata,
    validate,
)


def recipe(candidate="W-PM"):
    return {
        "candidate": candidate,
        "epochs": 2,
        "revision": "released-revision",
        "promoted": candidate != "ASR2",
        "decision_sha256": "paired-result-hash",
    }


class FollowupTests(unittest.TestCase):
    def test_final_replicas_share_one_output_and_have_one_gpu_each(self):
        selected = {**recipe(), "world_size": 2}
        runs = commands("source", selected, "final", "out", 7200)
        self.assertEqual([name for name, _, _ in runs], ["final", "final-rank1"])
        for rank, (_, command, env) in enumerate(runs):
            self.assertEqual(env["CUDA_VISIBLE_DEVICES"], str(rank))
            self.assertEqual(command[command.index("--world-size") + 1], "2")
            self.assertEqual(command[command.index("--rank") + 1], str(rank))
            self.assertEqual(command[command.index("--output") + 1], "out/final")
            self.assertEqual(command[command.index("--epochs") + 1], "2")
        self.assertEqual(
            runs[0][1][runs[0][1].index("--rendezvous") + 1],
            runs[1][1][runs[1][1].index("--rendezvous") + 1],
        )
        for candidate, mode, batch in (
            ("W-PM", "crossfit", 4),
            ("Q-X", "final", 4),
            ("W-PM", "final", 16),
        ):
            with (
                self.subTest(candidate=candidate, mode=mode),
                self.assertRaises(ValueError),
            ):
                validate(
                    {**recipe(candidate), "world_size": 2, "batch_size": batch},
                    mode,
                    7200,
                )

    def test_final_qwen_stages_pinned_metadata_without_model_tensors(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            model, inputs, stage = [
                root / name for name in ("model", "inputs", "stage")
            ]
            model.mkdir()
            stage.mkdir()
            for name in QWEN_METADATA:
                (model / name).write_text("metadata " + name)
            (model / "model.safetensors").write_bytes(b"never copy these tensors")
            record = prepare_qwen_metadata(model, inputs / "asr2-metadata.zlib")
            stage_qwen_metadata(stage, inputs, record)
            self.assertEqual(
                {p.name for p in (stage / "asr2").iterdir()}, QWEN_METADATA
            )
            for name in QWEN_METADATA:
                self.assertEqual(
                    (stage / "asr2" / name).read_bytes(), (model / name).read_bytes()
                )
            wrong = {
                **record,
                "files_sha256": {**record["files_sha256"], "config.json": "changed"},
            }
            with self.assertRaisesRegex(ValueError, "metadata changed"):
                stage_qwen_metadata(stage, inputs, wrong)
            (stage / "asr2/config.json").unlink()
            (stage / "asr2/config.json").symlink_to(model / "config.json")
            with self.assertRaisesRegex(ValueError, "symlink"):
                stage_qwen_metadata(stage, inputs, record)

    def test_memory_adjustment_preserves_epochs_split_and_effective_batch(self):
        selected = {**recipe(), "batch_size": 8}
        for mode, seconds in (("crossfit", 18000), ("final", 7200)):
            for _, command, _ in commands("source", selected, mode, "out", seconds):
                self.assertEqual(command[command.index("--batch-size") + 1], "8")
                self.assertEqual(command[command.index("--epochs") + 1], "2")
                self.assertNotIn("--lr-multiplier", command)
        for batch in (0, 3, 32, True, "8"):
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                validate({**recipe(), "batch_size": batch}, "final", 7200)
        with self.assertRaises(ValueError):
            validate({**recipe("ASR2"), "batch_size": 16}, "crossfit", 18000)

    def test_two_folds_have_separate_gpus_outputs_and_fixed_epochs(self):
        runs = commands("source", recipe(), "crossfit", "out", 18000)
        self.assertEqual([name for name, _, _ in runs], ["fold0", "fold1"])
        for fold, (_, command, env) in enumerate(runs):
            self.assertEqual(env["CUDA_VISIBLE_DEVICES"], str(fold))
            self.assertEqual(command[command.index("--fold") + 1], str(fold))
            self.assertEqual(command[command.index("--epochs") + 1], "2")
            self.assertIn(str(Path("out") / f"fold{fold}"), command)
        final = commands("source", recipe(), "final", "out", 7200)
        self.assertEqual(len(final), 1)
        self.assertNotIn("--fold", final[0][1])

    def test_qwen_crossfit_cannot_reuse_the_full_train_asr2_initialization(self):
        for candidate in ("Q-X", "ASR2"):
            for _, command, _ in commands(
                "source", recipe(candidate), "crossfit", "out", 18000
            ):
                self.assertIn("--crossfit-base-only", command)
                self.assertIn(str(Path("source/asr-base")), command)
                self.assertNotIn(str(Path("source/asr2")), command)
        command = commands("source", recipe("Q-X"), "final", "out", 7200)[0][1]
        self.assertIn(str(Path("source/asr2")), command)

    def test_promotion_and_budget_cannot_be_bypassed(self):
        for selected, mode, seconds in (
            ({**recipe(), "promoted": False}, "crossfit", 18000),
            (recipe("ASR2"), "final", 7200),
            ({**recipe("ASR2"), "epochs": 3}, "crossfit", 18000),
            (recipe(), "crossfit", 18001),
            (recipe(), "final", 7201),
        ):
            with (
                self.subTest(mode=mode, seconds=seconds),
                self.assertRaises(ValueError),
            ):
                validate(selected, mode, seconds)

    def test_budget_stop_without_completion_is_not_a_finished_fold(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("fold0", "fold1"):
                (root / name).mkdir()
                (root / name / "budget-stop.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "partial outputs"):
                require_completion(root, ("fold0", "fold1"), 2)
            for name in ("fold0", "fold1"):
                (root / name / "complete.json").write_text(
                    json.dumps({"epochs": 2, "smoke_passed": True})
                )
            require_completion(root, ("fold0", "fold1"), 2)

    def test_wpm_crossfit_finishes_all_epochs_without_experiment_timer(self):
        from types import SimpleNamespace

        from v22_asr_train import training_budget_exhausted

        selected = {**recipe(), "candidate": "W-PM", "epochs": 4,
                    "finish_fixed_epochs": True}
        runs = commands("source", selected, "crossfit", "out", 43200)
        for fold, (_, command, env) in enumerate(runs):
            self.assertIn("--finish-fixed-epochs", command)
            self.assertEqual(command[command.index("--epochs") + 1], "4")
            self.assertEqual(command[command.index("--fold") + 1], str(fold))
            self.assertEqual(env["CUDA_VISIBLE_DEVICES"], str(fold))
            self.assertNotIn("--resume-checkpoint", command)
            self.assertNotIn("--lr-multiplier", command)
        self.assertFalse(training_budget_exhausted(
            SimpleNamespace(finish_fixed_epochs=True, max_seconds=1), 1000000))
        self.assertTrue(training_budget_exhausted(SimpleNamespace(max_seconds=1), 2))
        with self.assertRaises(ValueError):
            validate(selected, "final", 7200)

    def test_preparation_reuses_private_audio_without_copying_weights(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary) / "parent"
            (parent / "kernel").mkdir(parents=True)
            (parent / "preflight.json").write_text(
                json.dumps({"source_sha256": "pinned-input"})
            )
            (parent / "kernel/kernel-metadata.json").write_text(
                json.dumps({"dataset_sources": ["private-original-input"]})
            )
            output = Path(temporary) / "followup"
            result = prepare(repo, parent, recipe(), "crossfit", output, 18000)
            self.assertEqual(result["source_dataset"], "private-original-input")
            self.assertFalse(result["new_local_weights"])
            self.assertFalse(result["public_or_private_test_included"])
            self.assertEqual(result["physical_gpu_hour_cap"], 10)
            notebook = json.loads((output / "kernel/notebook.ipynb").read_text())
            code = "".join(notebook["cells"][0]["source"])
            compile(code, "followup", "exec")
            self.assertIn("str(root/'scripts/v22_asr_followup.py')", code)
            with self.assertRaisesRegex(ValueError, "Never replace"):
                prepare(repo, parent, recipe(), "crossfit", output, 18000)

    def test_final_export_and_public_sanity_follow_training_without_public_in_train_command(
        self,
    ):
        train = commands("source", recipe(), "final", "out", 7200)[0][1]
        self.assertNotIn("sanity", " ".join(train))
        self.assertIn("6720", train)
        steps = final_commands("source", "out", recipe("Q-X"), "public-sanity", "pin")
        self.assertIn("--qwen-base", steps[0])
        self.assertIn(str(Path("out/final")), steps[0])
        self.assertIn(str(Path("out/export")), steps[0])
        self.assertNotIn("public-sanity", steps[0])
        self.assertIn("public-sanity", steps[1])
        self.assertIn("pin", steps[1])
        with self.assertRaisesRegex(ValueError, "Only the final"):
            prepare("repo", "parent", recipe(), "final", "out", 7200)
        with self.assertRaisesRegex(ValueError, "Only the final"):
            prepare(
                "repo",
                "parent",
                recipe(),
                "crossfit",
                "out",
                18000,
                public_root="public",
            )

    def test_final_input_is_separate_from_immutable_train_bundle(self):
        from tests.test_v22_asr_sanity import SanityTests

        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            SanityTests().public(root)
            parent = root / "parent"
            (parent / "kernel").mkdir(parents=True)
            (parent / "preflight.json").write_text(
                json.dumps({"source_sha256": "train-pin"})
            )
            (parent / "kernel/kernel-metadata.json").write_text(
                json.dumps({"dataset_sources": ["private-training-input"]})
            )
            output = root / "final"
            result = prepare(
                repo, parent, recipe(), "final", output, 7200, public_root=root
            )
            self.assertEqual(result["source_sha256"], "train-pin")
            self.assertEqual(result["public_inference_only_clips"], 20)
            self.assertFalse(result["public_or_private_test_used_for_training"])
            self.assertTrue(
                (output / "input/public-sanity/v22-asr-public-sanity.json").exists()
            )
            notebook = json.loads((output / "kernel/notebook.ipynb").read_text())
            compile("".join(notebook["cells"][0]["source"]), "final", "exec")


if __name__ == "__main__":
    unittest.main()

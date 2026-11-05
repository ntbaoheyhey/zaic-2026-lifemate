import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from r11_mlx_backward_probe import lora_configuration
from r11_pilot_gates import pilot_budget, verify_ladder, verify_recipe
from r11_rationalize import digest

from lifemate.run_io import atomic_json


class PilotGateTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {
                "id": f"source:{step}",
                "trajectory_id": "source:trajectory",
                "source_id": "source",
                "demonstration_sources": ["demo"],
                "step": step,
                "terminal": step == 1,
                "prompt": f"prompt{step}",
                "prompt_tokens": 4,
                "completion_tokens": 2,
                "total_tokens": 6,
            }
            for step in range(2)
        ]
        self.report = {
            "pairs": 2,
            "trajectories": 1,
            "no_call_trajectories": 0,
            "max_total_tokens": 6,
            "terminal_continuation_conflicts": 0,
            "recipe": {
                "retrieval": "e5",
                "max_seq_length": 8072,
                "training_empty_source_fraction": 0.079,
            },
        }
        self.config = {
            "updates": 64,
            "accumulation": 2,
            "checkpoint_steps": [32, 64],
            "seed": 2026,
            "peak_lr": 1e-5,
            "wall_seconds": 3000,
        }

    def check(self, rows=None):
        return verify_recipe(
            self.rows if rows is None else rows,
            self.report,
            {"source", "demo"},
            {"heldout"},
        )

    def test_partial_source_mixed_or_leaking_trajectory_is_rejected(self):
        self.assertEqual(self.check()["pairs"], 2)
        for change in [
            {"source_id": "heldout"},
            {"source_id": "demo"},
            {"demonstration_sources": ["source"]},
            {"demonstration_sources": ["heldout"]},
            {"step": 3},
            {"terminal": False},
        ]:
            rows = copy.deepcopy(self.rows)
            rows[1].update(change)
            with self.assertRaises(ValueError):
                self.check(rows)

    def test_prompt_terminal_conflict_and_mask_truncation_are_rejected(self):
        for change in [
            {"prompt": "prompt0"},
            {"completion_tokens": 0},
            {"total_tokens": 8073, "prompt_tokens": 8071},
        ]:
            rows = copy.deepcopy(self.rows)
            rows[1].update(change)
            with self.assertRaises(ValueError):
                self.check(rows)

    def test_failed_attempt_time_counts_and_cannot_be_doubled_or_hidden_as_running(
        self,
    ):
        attempt = {
            "job": "pilot1",
            "session": "R",
            "status": "failed",
            "started_at": "2026-11-05T00:00:00+00:00",
            "finished_at": "2026-11-05T00:05:00+00:00",
        }
        self.assertEqual(pilot_budget(self.config, [attempt])["previous_seconds"], 300)
        for previous in [
            [attempt, attempt],
            [{**attempt, "status": "running"}],
            [{**attempt, "finished_at": "2026-11-05T00:10:00+00:00"}],
        ]:
            with self.assertRaises(ValueError):
                pilot_budget(self.config, previous)

    def test_pilot_cannot_become_full_epoch_or_select_unplanned_checkpoint(self):
        for change in [
            {"updates": 3000, "checkpoint_steps": [3000]},
            {"checkpoint_steps": [64, 32]},
            {"checkpoint_steps": [32]},
            {"wall_seconds": 3601},
            {"seed": 99},
        ]:
            with self.assertRaises(ValueError):
                pilot_budget({**self.config, **change}, [])


class IndependentLadderTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.data = self.root / "train.jsonl"
        self.recipe = self.root / "recipe.json"
        self.data.write_text(
            "".join(
                json.dumps(
                    {
                        "id": key,
                        "source_id": "source",
                        "total_tokens": tokens,
                        "completion_tokens": 2,
                    }
                )
                + "\n"
                for key, tokens in [("min", 4), ("max", 8)]
            )
        )
        atomic_json(
            self.recipe,
            {
                "files_sha256": {str(self.data): digest(self.data)},
                "max_total_tokens": 8,
            },
        )
        self.probes, self.selections = {}, {}
        for stage, tokens in [
            ("tiny32", 32),
            ("tiny128", 128),
            ("whole_min", 4),
            ("whole_max", 8),
        ]:
            directory = self.root / stage
            directory.mkdir()
            self.probes[stage] = str(directory)
            gradients = {
                f"language_model.model.layers.31.module{i}.lora_{suffix}": np.ones(
                    (1, 1)
                )
                for i in range(7)
                for suffix in ("a", "b")
            }
            np.savez(directory / "gradients.npz", **gradients)
            report = {
                "status": "complete",
                "mode": "frozen-prefix",
                "gate_pass": True,
                "finite_gradients": True,
                "updates": 1,
                "update_audit": {"adapter_only_update": True},
                "model": "test-model",
                "model_identity": {"test": "identity"},
                "lora_config": lora_configuration(1),
                "runtime_versions": {"test": "cpu"},
                "input_token_sha256": "synthetic",
                "seed": 2026,
                "reference_loss": 1.0,
                "loss": 1.0,
                "gradient_l2": math.sqrt(14),
                "gradients_sha256": digest(directory / "gradients.npz"),
                "source_sha256": digest("scripts/r11_mlx_backward_probe.py"),
                "layers": 1,
                "frozen_prefix_eval_layers": 31,
                "trainable_parameters": 14,
                "whole_pair": stage.startswith("whole"),
                "tokens": tokens,
                "completion_tokens": 2,
            }
            if stage.startswith("whole"):
                selection_path = self.root / (stage + ".json")
                selection = {
                    "dataset": str(self.data),
                    "report": str(self.recipe),
                    "id": stage.split("_")[1],
                    "source_id": "source",
                    "total_tokens": tokens,
                }
                atomic_json(selection_path, selection)
                self.selections[stage] = str(selection_path)
                report["input"] = selection
                report["input_sha256"] = {
                    str(p): digest(p) for p in (selection_path, self.data, self.recipe)
                }
            atomic_json(directory / "run.json", report)

    def check(self, mode="frozen-prefix"):
        return verify_ladder(
            self.probes,
            {"test": "identity"},
            self.selections,
            self.data,
            self.recipe,
            mode=mode,
        )

    def test_materialized_ladder_requires_own_source_and_matched_suffix_gradients(self):
        for folder in self.probes.values():
            path = Path(folder) / "run.json"
            report = json.loads(path.read_text())
            report.update(
                mode="materialized-prefix",
                forward_source_sha256=digest("scripts/r11_materialized_prefix.py"),
                matched_suffix_gradient_relative_l2=0.0,
                matched_suffix_loss_relative=0.0,
            )
            atomic_json(path, report)
        self.check("materialized-prefix")
        path = Path(self.probes["tiny32"]) / "run.json"
        report = json.loads(path.read_text())
        for change in (
            {"forward_source_sha256": "stale"},
            {"matched_suffix_gradient_relative_l2": 0.0011},
            {"matched_suffix_loss_relative": float("nan")},
            {"mode": "frozen-prefix"},
        ):
            path.write_text(json.dumps({**report, **change}))
            with self.assertRaises(ValueError):
                self.check("materialized-prefix")

    def test_all_four_validated_artifacts_required_and_old_capacity_cannot_substitute(
        self,
    ):
        reports, hashes = self.check()
        self.assertEqual(len(reports), 4)
        self.assertEqual(len(hashes), 8)
        path = Path(self.probes["tiny32"]) / "run.json"
        report = json.loads(path.read_text())
        atomic_json(path, {**report, "layers": 16})
        with self.assertRaisesRegex(ValueError, "final block"):
            self.check()

    def test_shortest_pair_cannot_substitute_for_maximum_current_recipe_length(self):
        stage = "whole_max"
        minimum = json.loads((Path(self.probes["whole_min"]) / "run.json").read_text())
        atomic_json(Path(self.probes[stage]) / "run.json", minimum)
        self.selections[stage] = self.selections["whole_min"]
        with self.assertRaisesRegex(ValueError, "training-pair"):
            self.check()

    def test_changed_recipe_invalidates_completed_whole_prompt_gate(self):
        self.data.write_text(self.data.read_text() + "{}\n")
        with self.assertRaises(ValueError):
            self.check()


if __name__ == "__main__":
    unittest.main()

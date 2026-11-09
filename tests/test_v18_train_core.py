import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from v15_train_core import advance, epoch_order, validate_config, validate_progress
from v15_train_cuda import save_checkpoint, verify_checkpoint
from v18_train_core import checkpoint_due, checkpoint_steps


def config():
    return {
        "recipe": "v18-T1",
        "id": "T1-pilot",
        "epochs": 1,
        "optimizer_updates": 75,
        "checkpoint_policy": {
            "planned_updates": 60,
            "percentages": [50, 75, 100, 125],
            "wall_seconds": 43200,
            "retain_all": True,
        },
        "max_seq_length": 16384,
        "num_layers": 16,
        "expected_modules": 124,
        "expected_adapter_parameters": 16232448,
        "base_quantization": "nf4",
        "bitsandbytes_version": "0.50.2",
        "cuda_placement": "two-gpu-layer-split",
        "retrieval": "mmr_quota",
        "accumulation": 8,
        "learning_rate": 1e-4,
        "warmup_ratio": 0.05,
        "seed": 2026,
        "expected_base_parameters": 4539265536,
        "lora": {"rank": 16, "alpha": 32, "dropout": 0.05},
        "allowed_sources": [f"train_{i}" for i in range(588)],
        "heldout_sources": [f"held_{i}" for i in range(323)],
        "holdout_apps": [f"app_{i}" for i in range(6)],
        "expected_pairs": 1900,
    }


class T1TrainingTest(unittest.TestCase):
    def test_fixed_recipe_rejects_extra_steps_layers_and_source_overlap(self):
        original = config()
        validate_config(original)
        for key, value in [
            ("optimizer_updates", 200),
            ("id", "T1"),
            ("epochs", 2),
            ("num_layers", 32),
            ("expected_pairs", 599),
            ("expected_modules", 248),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_config({**original, key: value})
        bad = copy.deepcopy(original)
        bad["heldout_sources"][0] = bad["allowed_sources"][0]
        with self.assertRaises(ValueError):
            validate_config(bad)

    def test_resume_and_overflow_reach_125_percent_without_second_pass(self):
        c = config()
        p = {"epoch": 0, "cursor": 0, "optimizer_updates": 0, "attempts": 0}
        seen = []
        while p["optimizer_updates"] < c["optimizer_updates"]:
            order = epoch_order(c["expected_pairs"], c["seed"], p["epoch"])
            end = p["cursor"] + c["accumulation"]
            if p["attempts"] in (5, 61):
                p = advance(p, end, len(order), True)
                continue
            seen.extend(order[p["cursor"] : end])
            p = copy.deepcopy(advance(p, end, len(order), False))
            validate_progress(p, len(order), 8, 1)
        self.assertEqual(
            p, {"epoch": 0, "cursor": 600, "optimizer_updates": 75, "attempts": 77}
        )
        self.assertEqual(len(seen), len(set(seen)))

    def test_required_checkpoints_and_wall_boundary_survive_resume(self):
        c = config()
        self.assertEqual(checkpoint_steps(60), [30, 45, 60, 75])
        for bad in (0, -1, True, 60.5):
            with self.assertRaises(ValueError):
                checkpoint_steps(bad)
        p = {
            "optimizer_updates": 30,
            "training_seconds": 2000,
            "last_checkpoint_seconds": 0,
        }
        self.assertTrue(checkpoint_due(c, p))
        self.assertFalse(checkpoint_due(c, p, skipped=True))
        p.update(
            optimizer_updates=31, training_seconds=43201, last_checkpoint_seconds=43100
        )
        self.assertTrue(checkpoint_due(c, p, skipped=True))
        p["last_checkpoint_seconds"] = p["training_seconds"]
        self.assertFalse(checkpoint_due(c, p))
        for key, value in (
            ("retain_all", False),
            ("retain_all", 1),
            ("wall_seconds", 86400),
        ):
            bad = copy.deepcopy(c)
            bad["checkpoint_policy"][key] = value
            with self.assertRaises(ValueError):
                validate_config(bad)

    def test_real_checkpoint_writer_retains_all_pilot_boundaries_and_hashes(self):
        def write_adapter(folder, **_):
            (folder / "adapter_config.json").write_text("{}")
            (folder / "adapter_model.safetensors").write_bytes(b"adapter-fixture")

        torch = SimpleNamespace(
            save=lambda state, path: path.write_text(json.dumps(state)),
            get_rng_state=list,
            cuda=SimpleNamespace(get_rng_state_all=list),
        )
        state = SimpleNamespace(state_dict=lambda: {"state": "retained"})
        model = SimpleNamespace(save_pretrained=write_adapter)
        provenance = {"config": config()}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict("sys.modules", torch=torch),
        ):
            output = Path(tmp)
            saved = []
            for step in checkpoint_steps(60):
                progress = {
                    "epoch": 0,
                    "cursor": step * 8,
                    "optimizer_updates": step,
                    "attempts": step,
                }
                target = save_checkpoint(
                    model, state, state, output, progress, provenance
                )
                saved.append((target, progress))
                self.assertEqual(
                    save_checkpoint(model, state, state, output, progress, provenance),
                    target,
                )
            self.assertEqual(len(list(output.glob("checkpoint-*"))), 4)
            for target, progress in saved:
                self.assertEqual(verify_checkpoint(target, provenance), progress)
                self.assertIn(
                    "optimizer", json.loads((target / "training.pt").read_text())
                )
            (saved[0][0] / "training.pt").write_text("corrupt")
            with self.assertRaises(ValueError):
                verify_checkpoint(saved[0][0], provenance)


if __name__ == "__main__":
    unittest.main()

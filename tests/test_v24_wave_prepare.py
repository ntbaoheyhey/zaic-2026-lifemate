import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_training import fingerprint, sha
from v24_resample import selected_groups
from v24_wave_prepare import final_parent


class WavePreparationTests(unittest.TestCase):
    def fixture(self, root, *, final=True, optimizer=True):
        parent = {
            "job": "fixture-parent",
            "config": {"arm": {"seed": 2026}, "pool_pins": {"GOLD_ALL": "pin"}},
        }
        position = {"epoch": 1, "cursor": 7, "sources_seen": 3007}
        signature = fingerprint(parent["config"]["arm"], parent["config"]["pool_pins"])
        state = {**position, "fingerprint": signature, "attempted_updates": 1600}
        prefix = "fit/checkpoints/c00003007/"

        def write(name, value):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))

        write("fit/latest.json", {**position, "checkpoint": "c00003007"})
        write(prefix + "training.json", {"state": state})
        pins = {
            "training.json": sha(root / prefix / "training.json"),
            "adapter/adapter_model.safetensors": "remote-only-adapter",
        }
        if optimizer:
            pins["optimizer.pt"] = "remote-only-optimizer"
        write(
            prefix + "resume-receipt.json",
            {"fingerprint": signature, "next_position": position, "files_sha256": pins},
        )
        write(
            "fit/evaluation-queue/c00003007.json",
            {"final": final, "sources_seen": 3007},
        )
        files = {str(p.relative_to(root)): sha(p) for p in root.rglob("*.json")}
        write(
            "collection.json",
            {"job": parent["job"], "remote_status": "COMPLETE", "files_sha256": files},
        )
        return parent, state

    def test_final_receipts_preserve_exact_resume_without_local_weights(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, state = self.fixture(root)
            actual, contract = final_parent(parent, root)
            self.assertEqual(actual, state)
            self.assertEqual(contract["next_position"]["sources_seen"], 3007)
            self.assertFalse(list(root.rglob("*.pt")))
            (root / "fit/latest.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "receipt changed"):
                final_parent(parent, root)

    def test_incomplete_or_wrong_parent_cannot_launch_a_child(self):
        for options in ({"final": False}, {"optimizer": False}):
            with self.subTest(options=options), tempfile.TemporaryDirectory() as directory:
                parent, _ = self.fixture(Path(directory), **options)
                with self.assertRaisesRegex(ValueError, "exact final"):
                    final_parent(parent, directory)
        with tempfile.TemporaryDirectory() as directory:
            parent, _ = self.fixture(Path(directory))
            parent["job"] = "different-parent"
            with self.assertRaisesRegex(ValueError, "terminal parent"):
                final_parent(parent, directory)

    def test_resample_keeps_clean_noisy_groups_and_honors_exclusions(self):
        rows = [
            {"id": f"syn-{i}{view}", "parent_id": f"syn-{i}"}
            for i in range(10)
            for view in ("", ":noisy")
        ]
        original = copy.deepcopy(rows)
        chosen = selected_groups(rows, {"syn-3"}, "fixed", 4)
        self.assertEqual(len(chosen), 8)
        self.assertNotIn("syn-3", {r["parent_id"] for r in chosen})
        self.assertEqual(chosen, selected_groups(rows, {"syn-3"}, "fixed", 4))
        self.assertEqual(rows, original)
        for field in ("id", "parent_id"):
            for prefix in ("public_", "private_"):
                contaminated = copy.deepcopy(rows)
                contaminated[0][field] = prefix + "1"
                with self.assertRaisesRegex(ValueError, "Test sources"):
                    selected_groups(contaminated, set(), "fixed", 4)


if __name__ == "__main__":
    unittest.main()

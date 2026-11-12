import json
import tempfile
import unittest
from pathlib import Path

from v21_probe_recovery import failed_recovery_cost
from v2010_runtime import locate_parent
from v2010_stable import fingerprint, sha


class CheckpointRestoreTests(unittest.TestCase):
    def fixture(self, root, *, flat):
        parent = root / "input" / "checkpoint"
        parent.mkdir(parents=True)
        cfg = {
            "authorization": "USER-APPROVED v21",
            "fit_arm": "C1",
            "hard_wall_seconds": 3600,
        }
        blobs = {
            "adapter/adapter_model.safetensors": b"retained adapter",
            "adapter/adapter_config.json": b"{}",
            "optimizer.pt": b"retained optimizer and rng",
            "training.json": b"retained cursor240",
        }
        pins = {}
        for name, content in blobs.items():
            p = parent / (Path(name).name if flat else name)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content)
            pins[name] = sha(p)
        receipt = {
            "fingerprint": fingerprint(cfg),
            "next_position": {"epoch": 0, "cursor": 240},
            "files_sha256": pins,
        }
        p = parent / "resume-receipt.json"
        p.write_text(json.dumps(receipt))
        contract = {
            "receipt_sha256": sha(p),
            "next_position": receipt["next_position"],
            "guard_status": "CONTINUE",
            "remaining_seconds": 20000,
            "charged_seconds": 8800,
        }
        return parent, cfg, contract, blobs

    def test_flat_dataset_restores_exact_optimizer_rng_adapter_and_cursor(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            parent, cfg, contract, blobs = self.fixture(root, flat=True)
            with self.assertRaises(ValueError):
                locate_parent(root / "input", contract, cfg)
            restored = locate_parent(
                root / "input", contract, cfg, flat_destination=root / "stage"
            )
            for name, content in blobs.items():
                self.assertEqual((restored / name).read_bytes(), content)
            self.assertEqual(
                (restored / "resume-receipt.json").read_bytes(),
                (parent / "resume-receipt.json").read_bytes(),
            )
            self.assertFalse((parent / "adapter").exists())

    def test_nested_checkpoint_is_reused_and_changed_optimizer_is_rejected(self):
        for flat in (False, True):
            with self.subTest(flat=flat), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                parent, cfg, contract, _ = self.fixture(root, flat=flat)
                if not flat:
                    self.assertEqual(
                        locate_parent(root / "input", contract, cfg), parent
                    )
                (parent / "optimizer.pt").write_bytes(b"different state")
                with self.assertRaisesRegex(ValueError, "optimizer or adapter"):
                    locate_parent(
                        root / "input",
                        contract,
                        cfg,
                        flat_destination=root / "stage",
                    )
                self.assertFalse((root / "stage").exists())

    def test_failed_recovery_is_charged_and_cannot_discard_existing_predictions(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            contract = {"parent_plan_sha256": "parent", "checkpoint": {"job": "C1"}}
            plan = root / "plan.json"
            plan.write_text(
                json.dumps(
                    {
                        "job": "failed",
                        "training": False,
                        "probe_recovery": contract,
                    }
                )
            )
            collected = root / "collected"
            collected.mkdir()
            (collected / "collection.json").write_text(
                json.dumps(
                    {
                        "job": "failed",
                        "remote_status": "ERROR",
                        "gpu_hours_actual": 0.01,
                    }
                )
            )
            (collected / "wall-result.json").write_text(
                json.dumps({"elapsed_seconds": 40})
            )
            records = [{"plan": plan, "collected": collected}]
            cost, evidence = failed_recovery_cost(records, contract)
            self.assertEqual(cost, 40)
            self.assertEqual(
                evidence[0]["collection_sha256"], sha(collected / "collection.json")
            )
            with self.assertRaises(ValueError):
                failed_recovery_cost(records * 2, contract)
            (collected / "probe").mkdir()
            (collected / "probe/h20.jsonl").write_text('{"id":"already completed"}\n')
            with self.assertRaises(ValueError):
                failed_recovery_cost(records, contract)


if __name__ == "__main__":
    unittest.main()

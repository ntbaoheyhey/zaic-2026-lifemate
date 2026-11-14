"""Protect evidence indexing and stage ordering against misleading handoffs."""

import json
import tempfile
import unittest
from pathlib import Path

from dossier_manifest import (
    attach_executed_merge,
    digest,
    index_dossier,
    source_pins,
    stage_order,
)


class EvidenceIntegrityTests(unittest.TestCase):
    def merge_inputs(self):
        draft = {
            "status": "draft_incomplete_not_attachable",
            "pending_stages": [{"id": "f5-untied-merge", "depends_on": ["parent"]}],
            "stages": [
                {
                    "id": "parent",
                    "depends_on": [],
                    "output_files_sha256": {
                        "fit/checkpoints/c00001646/adapter/adapter.safetensors": "adapter-pin",
                    },
                }
            ],
            "inference_files_sha256": {
                "asr": {"asr.safetensors": "asr-pin"},
                "llm": {},
            },
            "unresolved_fields": [
                "inference_files_sha256.llm: pending",
                "source pending",
            ],
        }
        receipt = {
            "job": "merge-stage",
            "seed": 2026,
            "source_commit": "source-pin",
            "executed_worker_command": ["python", "worker.py"],
            "environment": {},
            "kernel_slug": "fixture/merge",
            "notebook_version": 1,
            "notebook_sha256": "notebook-pin",
            "training_performed": False,
            "base_weights_exported": False,
            "local_weight_verification_pending": True,
            "gpu_parity_pass": False,
            "provenance": {
                "alpha": 1.0,
                "adapter_files_sha256": {"adapter.safetensors": "adapter-pin"},
                "base_files_sha256": {},
            },
            "models": {
                "llm": {
                    "alpha": 1.0,
                    "name": "fixture/base",
                    "revision": "revision-pin",
                    "files_sha256": {"merged.safetensors": "merge-pin"},
                    "files_bytes": {"merged.safetensors": 10},
                },
                "asr": {"files_sha256": {"asr.safetensors": "asr-pin"}},
            },
        }
        return draft, receipt

    def test_merge_pins_do_not_clear_missing_sources_or_claim_qualification(self):
        draft, receipt = self.merge_inputs()
        result = attach_executed_merge(draft, receipt, {"worker.py": "source-pin"})
        self.assertEqual(result["status"], "draft_incomplete_not_attachable")
        self.assertEqual(result["unresolved_fields"], ["source pending"])
        self.assertFalse(result["stages"][-1]["reproduction_run_performed"])
        self.assertFalse(result["stages"][-1]["gpu_parity_pass_at_receipt"])
        self.assertEqual(draft["inference_files_sha256"]["llm"], {})
        with self.assertRaises(ValueError):
            attach_executed_merge(result, receipt, {"worker.py": "source-pin"})

    def test_merge_of_a_different_adapter_is_rejected(self):
        draft, receipt = self.merge_inputs()
        receipt["provenance"]["adapter_files_sha256"]["adapter.safetensors"] = "foreign"
        with self.assertRaisesRegex(ValueError, "adapter differs"):
            attach_executed_merge(draft, receipt, {"worker.py": "source-pin"})

    def test_descriptor_name_adaptation_preserves_provenance_and_command(self):
        draft, receipt = self.merge_inputs()
        original = {"worker.py": "source-pin", "Dockerfile": "descriptor-pin"}
        result = attach_executed_merge(draft, receipt, original)
        stage = result["stages"][-1]
        self.assertEqual(
            stage["source_files_sha256"],
            {"worker.py": "source-pin", "Dockerfile.txt": "descriptor-pin"},
        )
        self.assertEqual(original["Dockerfile"], "descriptor-pin")
        self.assertNotIn("Dockerfile.txt", original)
        self.assertEqual(stage["source_path_mapping"], {"Dockerfile.txt": "Dockerfile"})
        self.assertIn("cp Dockerfile.txt Dockerfile", stage["setup_instructions"])
        self.assertEqual(stage["commands"], [receipt["executed_worker_command"]])
        self.assertEqual(result["unresolved_fields"], ["source pending"])
        self.assertEqual(result["status"], "draft_incomplete_not_attachable")

    def test_descriptor_name_collision_cannot_overwrite_an_original_pin(self):
        draft, receipt = self.merge_inputs()
        with self.assertRaisesRegex(ValueError, "already exists"):
            attach_executed_merge(
                draft, receipt, {"Dockerfile": "one", "Dockerfile.txt": "two"}
            )

    def test_merge_cannot_replace_the_selected_asr(self):
        draft, receipt = self.merge_inputs()
        receipt["models"]["asr"]["files_sha256"]["asr.safetensors"] = "foreign"
        with self.assertRaisesRegex(ValueError, "changed the selected ASR"):
            attach_executed_merge(draft, receipt, {"worker.py": "source-pin"})

    def test_reindex_has_no_hash_cycle_or_stale_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = root / "receipt.json"
            receipt.write_text('{"epochs": 4}\n')
            first = index_dossier(root)
            second = index_dossier(root)
            self.assertEqual(first["files_sha256"], second["files_sha256"])
            self.assertNotIn("manifest.json", second["files_sha256"])
            content = json.loads((root / "FILES.json").read_text())
            self.assertEqual(content, {"receipt.json": digest(receipt)})
            receipt.write_text('{"epochs": 6}\n')
            third = index_dossier(root)
            self.assertNotEqual(second["files_sha256"], third["files_sha256"])
            for name, value in third["files_sha256"].items():
                self.assertEqual(value, digest(root / name))

    def test_model_bytes_and_symlinks_are_not_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            weight = root / "model.safetensors"
            weight.write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                source_pins(root)
            weight.unlink()
            target = root / "config.json"
            target.write_text("{}")
            (root / "alias.json").symlink_to(target)
            with self.assertRaises(ValueError):
                source_pins(root)
            with self.assertRaises(ValueError):
                index_dossier(root)

    def test_dependency_after_consumer_and_duplicate_are_rejected(self):
        parent = {"id": "stage-a", "depends_on": []}
        child = {"id": "stage-b", "depends_on": ["stage-a"]}
        self.assertEqual(set(stage_order([parent, child])), {"stage-a", "stage-b"})
        with self.assertRaises(ValueError):
            stage_order([child, parent])
        with self.assertRaises(ValueError):
            stage_order([parent, parent])


if __name__ == "__main__":
    unittest.main()

import json
import shutil
import unittest

import test_export_selected_llm_lora as fixtures
from kaggle_llm_export import locate_result, verify_source
from prepare_p2_llm_continuation import checkpoint_files, digest


class KernelExportInputTests(unittest.TestCase):
    def setUp(self):
        fixture = fixtures.SelectedLLMTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root, self.bundle = fixture.root, fixture.bundle
        self.result = self.root / "input/kernels/owner/slug/1/lora-epoch"
        self.result.parent.mkdir(parents=True)
        shutil.copytree(fixture.result, self.result)
        self.run = json.loads((self.result / "run.json").read_text())
        self.run.update(status="complete")
        self.run["progress"]["finished"] = True
        (self.result / "run.json").write_text(json.dumps(self.run))
        self.spec = {
            "training_run_sha256": digest(self.result / "run.json"),
            "checkpoint": fixture.best.name,
            "checkpoint_sha256": checkpoint_files(self.result / fixture.best.name),
        }

    def test_nested_kernel_mount_binds_exact_heldout_selected_checkpoint(self):
        result, _, selected = verify_source(self.root, self.bundle, self.spec)
        self.assertEqual(result, self.result.resolve())
        self.assertEqual(selected.name, "checkpoint-000050")

    def test_corrupted_run_or_duplicate_source_rejected(self):
        other = self.root / "duplicate/lora-epoch"
        other.parent.mkdir()
        shutil.copytree(self.result, other)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            locate_result(self.root, self.spec["training_run_sha256"])
        shutil.rmtree(other)
        (self.result / "run.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "exactly one"):
            locate_result(self.root, self.spec["training_run_sha256"])

    def test_changed_adapter_rejected_even_when_training_run_matches(self):
        (
            self.result / self.spec["checkpoint"] / "adapter_model.safetensors"
        ).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "differs from verified source"):
            verify_source(self.root, self.bundle, self.spec)

    def test_incomplete_epoch_rejected_even_with_matching_digest(self):
        self.run["progress"]["finished"] = False
        (self.result / "run.json").write_text(json.dumps(self.run))
        self.spec["training_run_sha256"] = digest(self.result / "run.json")
        with self.assertRaisesRegex(ValueError, "must be complete"):
            verify_source(self.root, self.bundle, self.spec)

    def test_wrong_checkpoint_and_changed_training_data_rejected(self):
        self.spec["checkpoint"] = "checkpoint-000100"
        with self.assertRaisesRegex(ValueError, "differs from verified source"):
            verify_source(self.root, self.bundle, self.spec)
        self.spec["checkpoint"] = "checkpoint-000050"
        (self.bundle / "train.jsonl").write_text("changed")
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            verify_source(self.root, self.bundle, self.spec)

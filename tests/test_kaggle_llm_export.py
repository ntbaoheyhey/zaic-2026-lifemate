import json
import shutil
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

import test_export_selected_llm_lora as fixtures
from kaggle_llm_export import locate_result, record_export_runtime, verify_source
from prepare_kaggle_llm_export import copy_selected_source, export_runtime_source
from prepare_p2_llm_continuation import checkpoint_files, digest


class ExportReceiptTests(unittest.TestCase):
    def test_final_receipt_matches_runtime_record_and_preserves_hashes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            record = {
                "status": "export-complete",
                "files_sha256": {"model.safetensors": "a" * 64},
                "checkpoint": "checkpoint-000200",
            }
            manifest = {"repo_id": "pinned-base", "conversion": record}
            (root / "run.json").write_text(json.dumps(record))
            (root / "download-manifest.json").write_text(json.dumps(manifest))
            runtime = {"platform": "kaggle", "dtype": "torch.float16"}
            record_export_runtime(root, runtime)
            saved = json.loads((root / "run.json").read_text())
            receipt = json.loads((root / "download-manifest.json").read_text())
            self.assertEqual(saved, {**record, **runtime})
            self.assertEqual(receipt["conversion"], saved)
            self.assertEqual(receipt["repo_id"], manifest["repo_id"])

    def test_mismatched_receipt_is_rejected_without_writing(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            record = {"status": "export-complete", "checkpoint": "selected"}
            original = json.dumps(record)
            (root / "run.json").write_text(original)
            (root / "download-manifest.json").write_text(
                json.dumps({"conversion": {**record, "checkpoint": "other"}})
            )
            with self.assertRaisesRegex(ValueError, "receipt differ"):
                record_export_runtime(root, {"platform": "kaggle"})
            self.assertEqual((root / "run.json").read_text(), original)


class ExportRuntimeBudgetTests(unittest.TestCase):
    def test_fast_and_main_sources_obey_export_budget(self):
        for training_budget in (4200, 5400):
            for smoke, budget in ((True, 900), (False, 3600)):
                with self.subTest(training_budget=training_budget, smoke=smoke):
                    source = f"""started = time.monotonic()
def run_stage(command, **kwargs):
    remaining = max(1, {training_budget} - (time.monotonic() - started))
    return subprocess.run(command, timeout=remaining, **kwargs)
"""
                    clock = Mock(side_effect=[100, 130])
                    run = Mock()
                    verify = Mock()
                    namespace = {
                        "time": SimpleNamespace(monotonic=clock),
                        "subprocess": SimpleNamespace(run=run),
                        "verify_source": verify,
                        "INPUT": "input",
                        "BUNDLE": "bundle",
                        "export_spec": {},
                        "TEMP": "temp",
                    }
                    exec(  # noqa: S102 - Execute only the fixed notebook fixture above.
                        export_runtime_source(source, smoke=smoke), namespace
                    )
                    namespace["run_stage"](["export"], check=True)
                    run.assert_called_once_with(
                        ["export"], timeout=budget - 30, check=True
                    )
                    verify.assert_called_once_with(
                        "input", "bundle", {}, extra_root="temp"
                    )

    def test_missing_or_ambiguous_budget_is_rejected(self):
        assignment = "remaining = max(1, 5400 - (time.monotonic() - started))\n"
        for source in ("remaining = custom_budget\n", assignment * 2):
            with (
                self.subTest(source=source),
                self.assertRaisesRegex(ValueError, "exactly one"),
            ):
                export_runtime_source(source, smoke=True)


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

    def test_portable_selected_source_resolves_all_four_mount_layouts(self):
        portable = self.root / "portable"
        selected = self.result / self.spec["checkpoint"]
        copied = copy_selected_source(self.result, selected, portable)
        self.assertEqual(digest(copied / "run.json"), self.spec["training_run_sha256"])
        latest = self.run["checkpoint"]
        self.assertEqual(
            {p.name for p in (copied / latest).iterdir()}, {"progress.json"}
        )
        for compressed in (False, True):
            for nested in (False, True):
                with (
                    self.subTest(compressed=compressed, nested=nested),
                    TemporaryDirectory() as directory,
                ):
                    root = Path(directory)
                    mount, temp = root / "input", root / "temp"
                    if nested:
                        mount /= "datasets/synthetic-owner/extra-level"
                    mount.mkdir(parents=True)
                    if compressed:
                        archive = mount / "training.tar.gz"
                        with tarfile.open(archive, "w:gz") as handle:
                            handle.add(portable / "source", arcname="source")
                        with tarfile.open(archive) as handle:
                            handle.extractall(temp, filter="data")
                    else:
                        shutil.copytree(portable / "source", mount / "source")
                    _, _, checkpoint = verify_source(
                        root / "input", self.bundle, self.spec, extra_root=temp
                    )
                    self.assertEqual(checkpoint.name, self.spec["checkpoint"])
                    self.assertEqual(
                        checkpoint_files(checkpoint), self.spec["checkpoint_sha256"]
                    )

    def test_conflicting_portable_and_kernel_sources_are_rejected(self):
        temp = self.root / "temp"
        copy_selected_source(self.result, self.result / self.spec["checkpoint"], temp)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            verify_source(self.result.parent, self.bundle, self.spec, extra_root=temp)

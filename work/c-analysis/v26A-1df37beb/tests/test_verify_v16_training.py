"""Reject corrupt, mismatched and reset-schedule training reports before scoring."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_v16_training as module


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="v15-synthetic-receipts-")
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.job = root / "synthetic-b1"
        self.reports = root / "reports"
        self.job.mkdir()
        self.reports.mkdir()
        cfg = {
            "id": "synthetic-b1",
            "model": {"repo_id": "synthetic", "revision": "a" * 40},
            "versions": {"torch": "2.8.0"},
            "expected_base_parameters": 4539265536,
            "expected_adapter_parameters": 1000,
            "expected_modules": 248,
            "expected_pairs": 2850,
            "accumulation": 8,
            "epochs": 3,
            "learning_rate": 2e-4,
            "warmup_ratio": 0.03,
            "asr_declared_parameters": 782426112,
            "retrieval": "mmr",
            "evaluation": {
                "runtime": {},
                "panels": {
                    "T100": [f"fit-{i}" for i in range(100)],
                    "H150": [f"heldout-{i}" for i in range(150)],
                },
            },
        }
        self.cfg = cfg
        self.write(self.job / "payload-config.json", cfg)
        self.write(self.job / "payload-report.json", {"max_tokens": 11445})
        self.write(
            self.job / "payload-research-manifest.json",
            {
                "files_sha256": {
                    "config.json": module.sha(self.job / "payload-config.json")
                }
            },
        )
        bundle_sha = module.sha(self.job / "payload-research-manifest.json")
        provenance = {
            "bundle_sha256": bundle_sha,
            "config": cfg,
            "model": cfg["model"],
            "versions": cfg["versions"],
            "base_sha256": {"base": "a" * 64},
        }
        state = {"epoch": 0, "cursor": 0, "optimizer_updates": 0, "attempts": 0}
        events = []
        for i in range(357):
            state = module.advance(state, min(state["cursor"] + 8, 2850), 2850, False)
            events.append(
                {
                    **state,
                    "skipped": False,
                    "seconds": 2.0,
                    "lr": module.schedule(i, 1071, 2e-4, 0.03),
                    "peak_gib": [10, 11],
                }
            )
        self.checkpoint = "checkpoint-000357-000357"
        prefix = self.reports / "training" / self.checkpoint
        self.write(prefix / "adapter_config.json", {"synthetic": True})
        self.write(
            prefix / "progress.json",
            {
                "provenance": provenance,
                "progress": state,
                "files_sha256": {
                    "adapter_config.json": module.sha(prefix / "adapter_config.json"),
                    "adapter_model.safetensors": "b" * 64,
                    "training.pt": "c" * 64,
                },
            },
        )
        self.write(
            self.reports / "training/run.json",
            {
                "provenance": provenance,
                "base_parameters": cfg["expected_base_parameters"],
                "adapter_parameters": cfg["expected_adapter_parameters"],
                "modules": [str(i) for i in range(248)],
                "status": "epoch-complete",
                "checkpoint": self.checkpoint,
                "progress": state,
                "elapsed_seconds": 900,
            },
        )
        self.write(
            self.reports / "training/gradient-preflight.json",
            {
                "finite_gradients": True,
                "loss": 1.0,
                "tokens": 11445,
                "adapter_tensors": 496,
                "peak_gib": [10, 11],
            },
        )
        self.write_lines(self.reports / "training/updates.jsonl", events)
        self.write(
            self.reports / "epoch-fp16/run.json",
            {
                "status": "export-complete",
                "epoch": 1,
                "train_id": cfg["id"],
                "retrieval": cfg["retrieval"],
                "bundle_sha256": bundle_sha,
                "epoch_checkpoint_sha256": module.sha(prefix / "progress.json"),
                "base_model": cfg["model"]["repo_id"],
                "base_revision": cfg["model"]["revision"],
                "merged_layers_verified": 248,
                "merged_layer_sha256": ["d" * 64] * 248,
                "saved_tensor_elements": 4539265536,
                "combined_with_declared_asr": 4539265536
                + cfg["asr_declared_parameters"],
            },
        )
        for panel, ids in cfg["evaluation"]["panels"].items():
            self.write(
                self.reports / (panel + ".run.json"),
                {
                    "status": "complete",
                    "panel": panel,
                    "samples": len(ids),
                    "config": cfg["evaluation"]["runtime"],
                    "retrieval": cfg["retrieval"],
                    "epoch": 1,
                    "input_manifest_sha256": bundle_sha,
                    "model_export_sha256": module.sha(
                        self.reports / "epoch-fp16/run.json"
                    ),
                    "mode": "Kaggle-T4-FP16-gold",
                },
            )
            for suffix in (".jsonl", ".traces.jsonl"):
                self.write_lines(
                    self.reports / (panel + suffix), [{"id": sid} for sid in ids]
                )
        self.refresh()

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    @staticmethod
    def write_lines(path, rows):
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))

    def refresh(self):
        self.write(
            self.reports / "collection.json",
            {
                "job": self.job.name,
                "notebook_version": 1,
                "observed_remote_status": "COMPLETE",
                "files": [
                    {
                        "path": str(p.relative_to(self.reports)),
                        "bytes": p.stat().st_size,
                        "sha256": module.sha(p),
                    }
                    for p in self.reports.rglob("*")
                    if p.is_file() and p.name != "collection.json"
                ],
            },
        )

    def test_accepts_complete_chain_without_claiming_quality(self):
        result = module.verify(self.job, self.reports)
        self.assertTrue(result["ready_to_score"])
        self.assertFalse(result["weights_downloaded"])
        self.assertNotIn("score", result)
        self.assertEqual(result["runtime"]["attempts"], 357)

    def test_refuses_changed_collected_bytes(self):
        with (self.reports / "T100.jsonl").open("a") as handle:
            handle.write("{}\n")
        with self.assertRaisesRegex(ValueError, "Collected bytes changed"):
            module.verify(self.job, self.reports)

    def test_refuses_wrong_export_even_with_valid_collection_hash(self):
        path = self.reports / "epoch-fp16/run.json"
        value = module.load(path)
        value["epoch_checkpoint_sha256"] = "f" * 64
        self.write(path, value)
        self.refresh()
        with self.assertRaisesRegex(ValueError, "Export provenance mismatch"):
            module.verify(self.job, self.reports)

    def test_refuses_incomplete_or_reordered_panels(self):
        path = self.reports / "T100.jsonl"
        path.write_text("\n".join(path.read_text().splitlines()[::-1]) + "\n")
        self.refresh()
        with self.assertRaisesRegex(ValueError, "Incomplete/reordered panel"):
            module.verify(self.job, self.reports)

    def test_refuses_schedule_drift(self):
        path = self.reports / "training/updates.jsonl"
        events = [json.loads(line) for line in path.read_text().splitlines()]
        events[55]["lr"] = 0.1
        self.write_lines(path, events)
        self.refresh()
        with self.assertRaisesRegex(ValueError, "learning-rate schedule mismatch"):
            module.verify(self.job, self.reports)

    def test_unfinished_epoch_returns_continuation_not_quality_gate(self):
        path = self.reports / "training/updates.jsonl"
        events = [json.loads(line) for line in path.read_text().splitlines()][:25]
        self.write_lines(path, events)
        state = {
            k: events[-1][k]
            for k in ("epoch", "cursor", "optimizer_updates", "attempts")
        }
        checkpoint = self.reports / "training" / self.checkpoint / "progress.json"
        saved = module.load(checkpoint)
        saved["progress"] = copy.deepcopy(state)
        self.write(checkpoint, saved)
        path = self.reports / "training/run.json"
        run = module.load(path)
        run.update(status="time-boundary", progress=state)
        run["checkpoint"] = "checkpoint-000025-000025"
        checkpoint.parent.rename(checkpoint.parent.with_name(run["checkpoint"]))
        self.write(path, run)
        self.refresh()
        result = module.verify(self.job, self.reports)
        self.assertFalse(result["ready_to_score"])
        self.assertEqual(result["progress"]["cursor"], 200)
        self.assertEqual(result["panels"], {})

    def make_continued(self):
        self.template = self.job
        self.job = self.job.with_name("continued-b1")
        self.job.mkdir()
        events_path = self.reports / "training/updates.jsonl"
        events = [json.loads(line) for line in events_path.read_text().splitlines()]
        parent = module.load(
            self.reports / "training" / self.checkpoint / "progress.json"
        )
        parent["progress"] = {
            k: events[144][k]
            for k in ("epoch", "cursor", "optimizer_updates", "attempts")
        }
        self.parent = self.template / "parent-progress.json"
        self.write(self.parent, parent)
        self.write_lines(events_path, events[145:])
        self.write(self.job / "kernel/notebook.ipynb", {"fixture": True})
        preflight = {
            "job": self.job.name,
            "parent_job": self.template.name,
            "parent_version": 1,
            "through_epoch": 1,
            "notebook_sha256": module.sha(self.job / "kernel/notebook.ipynb"),
            "bundle_sha256": parent["provenance"]["bundle_sha256"],
            "parent_progress_sha256": module.sha(self.parent),
            "checkpoint_files_sha256": parent["files_sha256"],
            "progress": parent["progress"],
        }
        self.write(self.job / "preflight.json", preflight)
        self.write(
            self.reports / "resume.json",
            {
                "parent_job": self.template.name,
                "parent_version": 1,
                "parent_progress_sha256": module.sha(self.parent),
                "progress": parent["progress"],
                "remote_weights_verified": True,
            },
        )
        self.refresh()

    def verify_continued(self):
        return module.verify(self.job, self.reports, self.template, self.parent)

    def test_continued_history_starts_at_verified_parent_boundary(self):
        self.make_continued()
        result = self.verify_continued()
        self.assertTrue(result["ready_to_score"])
        self.assertEqual(result["initial_progress"]["optimizer_updates"], 145)
        self.assertEqual(result["runtime"]["attempts"], 212)

    def test_continuation_refuses_wrong_parent_or_modified_notebook(self):
        self.make_continued()
        for path in (self.parent, self.job / "kernel/notebook.ipynb"):
            with self.subTest(path=path.name):
                original = path.read_text()
                path.write_text(original + " ")
                with self.assertRaises(ValueError):
                    self.verify_continued()
                path.write_text(original)

    def test_continuation_refuses_false_remote_weight_check_and_wrong_parent(self):
        self.make_continued()
        path = self.reports / "resume.json"
        original = module.load(path)
        for update in (
            {"remote_weights_verified": False},
            {"parent_job": "another-arm"},
        ):
            self.write(path, {**original, **update})
            self.refresh()
            with self.assertRaisesRegex(ValueError, "Remote resume evidence mismatch"):
                self.verify_continued()

    def test_continuation_refuses_reset_learning_rate(self):
        self.make_continued()
        path = self.reports / "training/updates.jsonl"
        events = [json.loads(line) for line in path.read_text().splitlines()]
        events[0]["lr"] = module.schedule(0, 1071, 2e-4, 0.03)
        self.write_lines(path, events)
        self.refresh()
        with self.assertRaisesRegex(ValueError, "learning-rate schedule mismatch"):
            self.verify_continued()


if __name__ == "__main__":
    unittest.main()

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from launch_v16_continuation import launch_metadata


class ContinuationPlacementTests(unittest.TestCase):
    def setUp(self):
        self.progress = {
            "progress": {"epoch": 1, "cursor": 0},
            "provenance": {"bundle_sha256": "a" * 64, "config": {"id": "B2"}},
            "files_sha256": {"training.pt": "b" * 64},
        }
        self.preflight = {
            "job": "v16-b2-epoch2-test",
            "parent_job": "v16-b2-epoch1-test",
            "dataset_reused": True,
            "seconds": 33000,
            "parent_version": 1,
            "through_epoch": 2,
            "bundle_sha256": "a" * 64,
            "parent_progress_sha256": "c" * 64,
            "progress": dict(self.progress["progress"]),
            "checkpoint_files_sha256": dict(self.progress["files_sha256"]),
            "four_layout_preflight": [
                {"archive": a, "nested": n, "passed": True}
                for a in [False, True]
                for n in [False, True]
            ],
            "epoch_gate": {
                "bundle_sha256": "a" * 64,
                "train_id": "B2",
                "epoch": 1,
                "panel": "T100",
                "score": 50.25,
                "prediction_sha256": "d" * 64,
                "epoch_checkpoint_sha256": "c" * 64,
            },
        }
        self.meta = {
            "id": "source/notebook-zaic26-v16-b2-epoch2-test",
            "is_private": True,
            "enable_gpu": True,
            "dataset_sources": ["source/frozen-input"],
            "kernel_sources": ["source/parent"],
        }
        self.claims = [
            {
                "job": "v16-b2-epoch1-test",
                "account": "acc2",
                "kernel_slug": "source/parent",
                "status": "done",
                "last_remote_status": "COMPLETE",
                "notebook_version": 1,
            }
        ]
        self.proof = {
            "passed": True,
            "model_loaded": False,
            "training_started": False,
            "results": [
                {
                    "bundle_sha256": "a" * 64,
                    "checkpoint_bytes_match": True,
                    "original_bundle_matches": True,
                }
            ],
        }

    def prepare(self, account="acc8"):
        return launch_metadata(
            self.meta,
            self.preflight,
            self.claims,
            account,
            "destination",
            self.progress,
            "c" * 64,
            self.proof,
        )

    def test_new_owner_preserves_parent_inputs_and_recipe(self):
        before = copy.deepcopy((self.meta, self.preflight, self.progress, self.claims))
        result, parent = self.prepare()
        self.assertEqual(
            result,
            {**self.meta, "id": "destination/notebook-zaic26-v16-b2-epoch2-test"},
        )
        self.assertEqual(parent, self.claims[0])
        self.assertEqual(
            before, (self.meta, self.preflight, self.progress, self.claims)
        )

    def test_epoch_one_cannot_move_accounts(self):
        self.preflight.update(through_epoch=1, epoch_gate=None)
        self.progress["progress"]["epoch"] = 0
        self.preflight["progress"]["epoch"] = 0
        self.prepare(account="acc2")
        with self.assertRaisesRegex(ValueError, "original account"):
            self.prepare()

    def test_strict_floor_and_checkpoint_binding_survive_placement(self):
        for change in [
            {"score": 50.24},
            {"score": float("nan")},
            {"train_id": "B1"},
            {"epoch_checkpoint_sha256": "e" * 64},
        ]:
            with self.subTest(change=change):
                gate = self.preflight["epoch_gate"]
                self.preflight["epoch_gate"] = {**gate, **change}
                with self.assertRaises(ValueError):
                    self.prepare()
                self.preflight["epoch_gate"] = gate

    def test_source_version_running_parent_and_busy_destination_refuse_launch(self):
        for change in [
            {"notebook_version": 2},
            {"status": "running"},
            {"kernel_slug": "source/another"},
            {"last_remote_status": "ERROR"},
        ]:
            with self.subTest(change=change):
                parent = self.claims[0]
                self.claims[0] = {**parent, **change}
                with self.assertRaises(ValueError):
                    self.prepare()
                self.claims[0] = parent
        self.claims.append({"job": "external", "account": "acc8", "status": "running"})
        with self.assertRaisesRegex(ValueError, "reserved"):
            self.prepare()

    def test_failed_probe_or_synthetic_preflight_cannot_launch(self):
        self.proof["passed"] = False
        with self.assertRaisesRegex(ValueError, "mount check"):
            self.prepare()
        self.proof["passed"] = True
        self.preflight["launch_allowed"] = False
        with self.assertRaisesRegex(ValueError, "real, private"):
            self.prepare()

    def test_repeated_continuations_count_distinct_accounts(self):
        self.claims[0]["parent_job"] = "previous"
        self.claims.append({"job": "previous", "account": "acc3", "status": "done"})
        self.prepare()
        self.claims[-1]["parent_job"] = "original"
        self.claims.append({"job": "original", "account": "acc4", "status": "done"})
        with self.assertRaisesRegex(ValueError, "at most three accounts"):
            self.prepare()


if __name__ == "__main__":
    unittest.main()

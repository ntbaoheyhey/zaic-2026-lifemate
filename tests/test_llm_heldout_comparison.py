import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from p2_train_lora_cuda import digest, write
from prepare_llm_heldout_comparison import matched_rows, prepare


class MatchedHeldoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.left, self.right = self.root / "left", self.root / "right"
        original = {
            "dataset_sha256": "fixture",
            "partitions": {"train": list(range(1081))},
        }
        partition = {
            "dataset_sha256": "fixture",
            "partitions": {"train": list(range(1, 1081)), "train-heldout": [0]},
        }
        self.rows = [
            {
                "id": str(n),
                "source_id": 0,
                "input_mode": "asr",
                "prompt": "p",
                "completion": "c",
                "prompt_tokens": length - 1,
                "completion_tokens": 1,
                "total_tokens": length,
            }
            for n, length in enumerate((4, 8))
        ]
        for path, cap in ((self.left, 4), (self.right, 8)):
            path.mkdir()
            write(
                path / "config.json",
                {
                    "job_id": path.name,
                    "g3_passed": True,
                    "controller": "native",
                    "max_seq_length": cap,
                    "learning_rate": 0.0001,
                },
            )
            write(path / "partition.json", partition)
            write(path / "original-train-only.json", original)
            (path / "train.jsonl").write_text("fixture train\n")
            (path / "runtime.py").write_text("# identical runtime\n")
            (path / "train-heldout.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in self.rows)
            )
            self.manifest(path)

    @staticmethod
    def manifest(path):
        write(
            path / "manifest.json",
            {
                "original_split_sha256": "fixture-split",
                "files_sha256": {
                    p.name: digest(p)
                    for p in path.iterdir()
                    if p.name != "manifest.json"
                },
            },
        )

    def test_exact_shared_rows_and_fresh_output(self):
        output = self.root / "comparison"
        self.assertEqual(prepare(self.left, self.right, output)["examples"], 1)
        rows = [
            json.loads(line)
            for line in (output / "train-heldout.jsonl").read_text().splitlines()
        ]
        self.assertEqual(rows, self.rows[:1])
        record = json.loads((output / "run.json").read_text())
        self.assertFalse(record["model_loaded"])
        with self.assertRaisesRegex(ValueError, "fresh"):
            prepare(self.left, self.right, output)

    def test_changed_target_or_runtime_is_rejected_even_with_fresh_hash(self):
        path = self.right / "train-heldout.jsonl"
        path.write_text(
            path.read_text().replace('"completion": "c"', '"completion": "x"')
        )
        self.manifest(self.right)
        with self.assertRaisesRegex(ValueError, "identical"):
            matched_rows(self.left, self.right)
        path.write_bytes((self.left / path.name).read_bytes())
        config = json.loads((self.right / "config.json").read_text())
        config["learning_rate"] = 0.00005
        write(self.right / "config.json", config)
        self.manifest(self.right)
        with self.assertRaisesRegex(ValueError, "same runtime"):
            matched_rows(self.left, self.right)

    def test_partition_overlap_and_outside_train_fail(self):
        for parts in (
            {"train": [0], "train-heldout": [0]},
            {"train": [1], "train-heldout": [1081]},
        ):
            for path in (self.left, self.right):
                write(
                    path / "partition.json",
                    {"dataset_sha256": "fixture", "partitions": parts},
                )
                self.manifest(path)
            with self.assertRaisesRegex(ValueError, "overlap or include"):
                matched_rows(self.left, self.right)

    def test_changed_bundle_bytes_fail_before_preparing(self):
        (self.left / "train-heldout.jsonl").write_text("changed\n")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            matched_rows(self.left, self.right)

    def test_different_runtime_snapshot_or_split_provenance_is_rejected(self):
        (self.right / "runtime.py").write_text("# changed runtime\n")
        self.manifest(self.right)
        with self.assertRaisesRegex(ValueError, "Runtime bytes"):
            matched_rows(self.left, self.right)
        (self.right / "runtime.py").write_bytes((self.left / "runtime.py").read_bytes())
        self.manifest(self.right)
        manifest = json.loads((self.right / "manifest.json").read_text())
        manifest["original_split_sha256"] = "different-split"
        write(self.right / "manifest.json", manifest)
        with self.assertRaisesRegex(ValueError, "split provenance"):
            matched_rows(self.left, self.right)

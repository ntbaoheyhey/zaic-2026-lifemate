import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_latency import digest, summarize, verify_bundle
from prepare_cuda_latency import sanitize, validate_selection
from test_trajectories import fixture


class CudaLatencyTests(unittest.TestCase):
    def test_input_whitelist_drops_labels_state_and_unlisted_context(self):
        row, _ = fixture()
        row["history"] = [
            {
                "role": "user",
                "audio": "prior.wav",
                "audio_text": "Câu trước",
                "label": "SECRET",
            },
            {
                "role": "assistant",
                "text": "Đã lưu",
                "tool_calls": [],
                "hidden": "SECRET",
            },
        ]
        safe = sanitize(row)
        self.assertNotIn("label", safe)
        self.assertNotIn("final_state", safe)
        self.assertNotIn("hidden", safe["context"]["installed_apps"]["notes"])
        self.assertEqual(
            safe["history"][0],
            {"role": "user", "audio": "prior.wav", "audio_text": "Câu trước"},
        )
        self.assertEqual(
            safe["history"][1],
            {"role": "assistant", "text": "Đã lưu", "tool_calls": []},
        )

    def test_selection_rejects_smoke_mismatched_reference_and_heldout_overlap(self):
        ids = [f"sample-{i}" for i in range(152)]
        original = {
            "dataset_sha256": "hash",
            "partitions": {"dev": ids + ["b"], "validation": ["v"]},
        }
        dev_ab = {
            "dataset_sha256": "hash",
            "partitions": {"dev-A": ids, "dev-B": ["b"]},
        }
        run = {
            "status": "complete",
            "mode": "gold-transcript-train-diagnostic",
            "dataset_sha256": "hash",
            "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
            "config": {"backend": "mlx", "controller": "native"},
        }
        predictions = [{"id": sid} for sid in ids]
        self.assertEqual(validate_selection(original, dev_ab, run, predictions), ids)
        for key, value in (
            ("status", "running"),
            ("mode", "live-audio"),
            ("dataset_sha256", "other"),
            ("selection_sha256", "wrong"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_selection(original, dev_ab, {**run, key: value}, predictions)
        for replacement in (
            ids[:10],
            [*ids[:-1], "v"],
            [*ids[:-1], "b"],
            [*ids[:-1], ids[0]],
        ):
            other = copy.deepcopy(dev_ab)
            other["partitions"]["dev-A"] = replacement
            with self.assertRaises(ValueError):
                validate_selection(original, other, run, predictions)
        with self.assertRaises(ValueError):
            validate_selection(original, dev_ab, run, predictions[::-1])
        original["partitions"]["validation"].append(ids[0])
        with self.assertRaisesRegex(ValueError, "Validation"):
            validate_selection(original, dev_ab, run, predictions)

    def test_bundle_integrity_rejects_tampered_input_and_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data/train/train.jsonl"
            data.parent.mkdir(parents=True)
            ids = [f"sample-{i}" for i in range(152)]
            data.write_text("".join(json.dumps({"id": sid}) + "\n" for sid in ids))
            (root / "dev-a.json").write_text(
                json.dumps(
                    {
                        "partitions": {"dev-A": ids},
                        "dataset_sha256": digest(data),
                    }
                )
            )
            files = {
                "dev-a.json": digest(root / "dev-a.json"),
                "data/train/train.jsonl": digest(data),
            }
            (root / "bundle.json").write_text(json.dumps({"files_sha256": files}))
            self.assertEqual(verify_bundle(root)[1], ids)
            data.write_text(data.read_text() + "\n")
            with self.assertRaisesRegex(ValueError, "provenance"):
                verify_bundle(root)
            (root / "bundle.json").write_text(
                json.dumps({"files_sha256": {"../outside": "ignored"}})
            )
            with self.assertRaisesRegex(ValueError, "provenance"):
                verify_bundle(root)

    def test_summary_measures_parity_and_does_not_claim_watchdog_or_g5(self):
        ids = [str(i) for i in range(20)]
        predictions = [
            {"id": sid, "tool_calls": [], "state_hash": "hash"} for sid in ids
        ]
        reference = copy.deepcopy(predictions[:10])
        predictions[0]["tool_calls"] = [{"name": "notes.write", "arguments": {}}]
        predictions[1]["state_hash"] = "different"
        traces = [
            {
                "id": sid,
                "elapsed_seconds": i + 1,
                "timed_out": i == 19,
                "memory": {"cuda_peak_allocated_gib": 7},
            }
            for i, sid in enumerate(ids)
        ]
        report = summarize(predictions, traces, reference, ids)
        self.assertEqual(report["p95_seconds"], 19)
        self.assertEqual(report["p50_seconds"], 10.5)
        self.assertEqual(report["timeouts"], 1)
        self.assertEqual(report["cuda_peak_allocated_gib"], 7)
        self.assertEqual(report["parity"]["ordered_calls_different"], 1)
        self.assertEqual(report["parity"]["state_hash_equal"], 9)
        self.assertFalse(report["g5_passed"])
        self.assertIsNone(report["watchdog_seconds"])
        with self.assertRaises(ValueError):
            summarize(predictions, traces[:-1], reference, ids)
        traces[0]["elapsed_seconds"] = float("nan")
        with self.assertRaises(ValueError):
            summarize(predictions, traces, reference, ids)


if __name__ == "__main__":
    unittest.main()

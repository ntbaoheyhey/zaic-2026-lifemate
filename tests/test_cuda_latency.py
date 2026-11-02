import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_latency import digest, summarize, verify_bundle
from prepare_cuda_latency import best_options, sanitize, validate_selection
from test_trajectories import fixture


class CudaLatencyTests(unittest.TestCase):
    def test_bundle_pins_current_best_and_rejects_stale_reference_or_flags(self):
        cfg = {
            "model": "models/test",
            "controller": "native",
            "timeout": 30,
            "max_steps": 10,
            "max_tokens": 256,
            "context_limit": 16384,
        }
        state = {
            "best": {
                "model": "models/test",
                "controller": "native",
                "flags": [],
                "gold_output": "outputs/test.jsonl",
            }
        }
        options = best_options(state, {"config": cfg}, "outputs/test.jsonl")
        self.assertFalse(options["ask_policy_fix"])
        self.assertFalse(options["normalize_arguments"])
        for change in (
            {"controller": "baseline"},
            {"ask_policy_fix": True},
            {"model": "models/other"},
            {"timeout": 31},
        ):
            with self.assertRaises(ValueError):
                best_options(state, {"config": {**cfg, **change}}, "outputs/test.jsonl")
        with self.assertRaises(ValueError):
            best_options(state, {"config": cfg}, "outputs/stale.jsonl")

    def test_latency_flags_roundtrip_and_reject_silent_configuration_drift(self):
        cfg = {
            "model": "models/test",
            "controller": "native",
            "timeout": 30,
            "max_steps": 10,
            "max_tokens": 256,
            "context_limit": 16384,
            "block_repeated_calls": True,
            "soft_stop_seconds": 8.0,
        }
        state = {
            "best": {
                "model": "models/test",
                "controller": "native",
                "gold_output": "outputs/test.jsonl",
                "flags": ["--block-repeated-calls", "--soft-stop-seconds", "8"],
            }
        }
        options = best_options(state, {"config": cfg}, "outputs/test.jsonl")
        self.assertTrue(options["block_repeated_calls"])
        self.assertEqual(options["soft_stop_seconds"], 8)
        for flags in (
            [],
            ["--block-repeated-calls"],
            ["--soft-stop-seconds", "8"],
            ["--block-repeated-calls", "--soft-stop-seconds", "7"],
            ["--soft-stop-seconds"],
            ["--soft-stop-seconds", "nan"],
            ["--soft-stop-seconds", "-1"],
            ["--unsupported"],
        ):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                state["best"]["flags"] = flags
                best_options(state, {"config": cfg}, "outputs/test.jsonl")
        state["best"]["flags"] = ["block_repeated_calls"]
        cfg["soft_stop_seconds"] = 0.0
        self.assertTrue(
            best_options(state, {"config": cfg}, "outputs/test.jsonl")[
                "block_repeated_calls"
            ]
        )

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
            (root / "unlisted.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Unlisted"):
                verify_bundle(root)
            (root / "unlisted.json").unlink()
            original_data = data.read_text()
            data.write_text(
                original_data.replace(
                    '{"id": "sample-0"}',
                    '{"id": "sample-0", "history": [{"label": "blocked"}]}',
                )
            )
            files["data/train/train.jsonl"] = digest(data)
            manifest = json.loads((root / "dev-a.json").read_text())
            manifest["dataset_sha256"] = digest(data)
            (root / "dev-a.json").write_text(json.dumps(manifest))
            files["dev-a.json"] = digest(root / "dev-a.json")
            (root / "bundle.json").write_text(json.dumps({"files_sha256": files}))
            with self.assertRaisesRegex(ValueError, "Forbidden nested"):
                verify_bundle(root)
            # A domain field named label in past tool arguments/results is an
            # observed input, not a supervision label. Keep it intact.
            first = {
                "id": "sample-0",
                "history": [
                    {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "name": "synthetic.write",
                                "arguments": {"label": "observed"},
                            }
                        ],
                        "tool_results": [
                            {"ok": True, "items": [{"label": "observed"}]}
                        ],
                    }
                ],
            }
            lines = original_data.splitlines()
            lines[0] = json.dumps(first)
            data.write_text("\n".join(lines) + "\n")
            files["data/train/train.jsonl"] = digest(data)
            manifest["dataset_sha256"] = digest(data)
            (root / "dev-a.json").write_text(json.dumps(manifest))
            files["dev-a.json"] = digest(root / "dev-a.json")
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
        for trace in traces:
            trace.update(watchdog_seconds=30, watchdog_kind="spawn-process-sigkill")
        predictions[1]["state_hash"] = reference[1]["state_hash"] = None
        guarded = summarize(predictions, traces, reference, ids)
        self.assertEqual(guarded["watchdog_seconds"], 30)
        self.assertEqual(guarded["parity"]["state_hash_equal"], 9)
        self.assertFalse(guarded["g5_passed"])
        with self.assertRaises(ValueError):
            summarize(predictions, traces[:-1], reference, ids)
        traces[0]["elapsed_seconds"] = float("nan")
        with self.assertRaises(ValueError):
            summarize(predictions, traces, reference, ids)


if __name__ == "__main__":
    unittest.main()

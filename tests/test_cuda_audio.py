import copy
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_asr_hf_port
from cuda_audio import CudaAudioSample, summarize_audio, verify_checkpoint
from cuda_latency import digest, verify_bundle
from prepare_asr_hf import convert
from prepare_cuda_audio import strip_transcripts
from test_submission_runtime import SyntheticEnv


class CudaAudioTests(unittest.TestCase):
    def merged_fixture(self, root, *, asr):
        raw = json.dumps(
            {"weight": {"dtype": "F16", "shape": [2, 2], "data_offsets": [0, 8]}}
        ).encode()
        (root / "model.safetensors").write_bytes(
            struct.pack("<Q", len(raw)) + raw + b"\x00" * 8
        )
        (root / "config.json").write_text("{}")
        record = {
            "status": "export-complete",
            "base_model": "synthetic/model",
            "base_revision": "pinned",
            "base_parameters": 4,
            "saved_tensor_elements": 4,
            "merged_layers_verified": 1,
            "best_loss": 0.5,
            "training_completed": asr,
            "adapter_sha256": "adapter-hash",
            "checkpoint_sha256": {"adapter_model.safetensors": "adapter-hash"},
            "merged_layer_sha256": {"weight": "layer-hash"},
            "files_sha256": {p.name: digest(p) for p in root.iterdir()},
        }
        (root / "run.json").write_text(json.dumps(record))
        expected = {
            "repo_id": record["base_model"],
            "revision": record["base_revision"],
            "base_parameter_count": 6,
        }
        return record, expected

    def test_merged_cpu_export_uses_actual_tied_count_and_preserves_audit(self):
        for asr in (False, True):
            with self.subTest(asr=asr), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                record, expected = self.merged_fixture(root, asr=asr)
                result = verify_checkpoint(root, expected, converted=asr)
                self.assertEqual(result["tensor_elements_conservative"], 4)
                self.assertEqual(result["manifest"]["conversion"], record)
                self.assertIn("run.json", result["files_sha256"])
                (root / "config.json").write_text('{"changed":true}')
                with self.assertRaisesRegex(ValueError, "bytes differ"):
                    verify_checkpoint(root, expected, converted=asr)

    def test_merged_checkpoint_rejects_incomplete_wrong_pin_and_false_count(self):
        for asr in (False, True):
            with self.subTest(asr=asr), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                record, expected = self.merged_fixture(root, asr=asr)
                changes = [
                    {"base_revision": "wrong"},
                    {"merged_layers_verified": 0},
                    {"best_loss": float("nan")},
                    {"base_parameters": 3},
                    {"training_completed": False} if asr else {"checkpoint_sha256": {}},
                ]
                for change in changes:
                    (root / "run.json").write_text(json.dumps({**record, **change}))
                    with self.subTest(change=change), self.assertRaises(ValueError):
                        verify_checkpoint(root, expected, converted=asr)

    def test_merged_export_rejects_conflicting_download_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record, expected = self.merged_fixture(root, asr=False)
            pin = {**expected, "conversion": record}
            (root / "download-manifest.json").write_text(json.dumps(pin))
            verify_checkpoint(root, expected)
            pin["conversion"] = {**record, "best_loss": 0.1}
            (root / "download-manifest.json").write_text(json.dumps(pin))
            with self.assertRaisesRegex(ValueError, "records differ"):
                verify_checkpoint(root, expected)

    def test_watchdog_memory_coverage_is_reported_without_inventing_missing_peaks(self):
        ids = ["synthetic-a", "synthetic-b"]
        predictions = [{"id": sid} for sid in ids]
        traces = [
            {"id": ids[0], "elapsed_seconds": 30, "timed_out": True},
            {
                "id": ids[1],
                "elapsed_seconds": 2,
                "memory": {"cuda_peak_allocated_gib": 10},
            },
        ]
        summary = summarize_audio(predictions, traces, ids)
        self.assertIsNone(summary["cuda_peak_allocated_gib"])
        self.assertEqual(summary["cuda_peak_observed_gib"], 10)
        self.assertEqual(summary["cuda_peak_observed_samples"], 1)
        self.assertEqual(summary["timeouts"], 1)

    def test_bundle_allows_only_referenced_audio_and_rejects_gold_transcripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audio = root / "data/train/audio/one.wav"
            audio.parent.mkdir(parents=True)
            audio.write_bytes(b"synthetic wav contents")
            ids = [f"sample-{i}" for i in range(152)]
            rows = [{"id": sid, "audio": "audio/one.wav"} for sid in ids]

            def write_bundle():
                data = root / "data/train/train.jsonl"
                data.write_text("".join(json.dumps(row) + "\n" for row in rows))
                (root / "dev-a.json").write_text(
                    json.dumps(
                        {"partitions": {"dev-A": ids}, "dataset_sha256": digest(data)}
                    )
                )
                files = {
                    str(p.relative_to(root)): digest(p)
                    for p in root.rglob("*")
                    if p.is_file() and p.name != "bundle.json"
                }
                (root / "bundle.json").write_text(
                    json.dumps({"input_mode": "audio", "files_sha256": files})
                )

            write_bundle()
            self.assertEqual(verify_bundle(root, audio=True)[1], ids)
            with self.assertRaisesRegex(ValueError, "input mode"):
                verify_bundle(root)
            rows[0]["audio_text"] = "gold must not be uploaded"
            write_bundle()
            with self.assertRaisesRegex(ValueError, "gold transcripts"):
                verify_bundle(root, audio=True)
            del rows[0]["audio_text"]
            extra = audio.with_name("unreferenced.wav")
            extra.write_bytes(b"not part of selection")
            write_bundle()
            with self.assertRaisesRegex(ValueError, "Non-dev-A"):
                verify_bundle(root, audio=True)

    def test_strips_current_and_history_gold_without_mutating_observed_history(self):
        row = {
            "id": "synthetic",
            "audio": "audio/current.wav",
            "audio_text": "private gold",
            "history": [
                {
                    "role": "user",
                    "audio": "audio/prior.wav",
                    "audio_text": "gold",
                    "text": "gold",
                },
                {"role": "assistant", "text": "observed reply", "tool_calls": []},
            ],
        }
        snapshot = copy.deepcopy(row)
        result = strip_transcripts(row)
        self.assertEqual(row, snapshot)
        self.assertNotIn("audio_text", result)
        self.assertEqual(
            result["history"][0], {"role": "user", "audio": "audio/prior.wav"}
        )
        self.assertEqual(result["history"][1], row["history"][1])

    def test_live_asr_reaches_pipeline_in_one_recorded_environment(self):
        sample = CudaAudioSample.__new__(CudaAudioSample)
        sample.root, sample.catalog, sample.backend, sample.asr = (
            Path("."),
            {},
            object(),
            object(),
        )
        sample.config = {
            "controller": "native",
            "context_limit": 100,
            "block_repeated_calls": True,
            "timeout": 30,
        }
        sample.tensor_count, sample.asr_count = 100, 20
        sample.reset_memory_peak = Mock()
        sample.runtime = SimpleNamespace(ToolEnv=Mock(return_value=SyntheticEnv()))
        events = []

        def pipeline(row, split, root, catalog, env, backend, **kwargs):
            sample.reset_memory_peak.assert_called_once_with()
            self.assertIs(kwargs["asr"], sample.asr)
            self.assertEqual(kwargs["timeout"], 30)
            self.assertTrue(kwargs["block_repeated_calls"])
            self.assertNotIn("transcripts", kwargs)
            env.call("synthetic.write", {"value": 2})
            return (
                {
                    "tool_calls": env.get_tool_calls(),
                    "state_hash": env.get_state_hash(),
                },
                {},
                None,
            )

        with patch("lifemate.pipeline.run_sample", side_effect=pipeline):
            result = sample(
                {"id": "synthetic"}, lambda e: events.append(copy.deepcopy(e))
            )
        sample.runtime.ToolEnv.assert_called_once_with(
            "train", "synthetic", root=Path(".")
        )
        self.assertEqual(result["prediction"]["tool_calls"], events[-1]["tool_calls"])
        self.assertEqual(result["trace"]["actual_asr_parameters"], 20)

    def test_audio_summary_reports_full_deadline_and_never_claims_gold_parity_or_g5(
        self,
    ):
        ids = [str(i) for i in range(100)]
        pred = [{"id": i} for i in ids]
        trace = [
            {
                "id": i,
                "elapsed_seconds": 20.0,
                "timed_out": False,
                "watchdog_seconds": 30,
                "watchdog_kind": "spawn-process-sigkill",
                "actual_llm_parameters": 100,
                "actual_asr_parameters": 20,
            }
            for i in ids
        ]
        summary = summarize_audio(pred, trace, ids)
        self.assertTrue(summary["latency_thresholds_met"])
        self.assertFalse(summary["g5_passed"])
        self.assertNotIn("parity", summary)
        for t in trace[:3]:
            t.update(timed_out=True, elapsed_seconds=30.1)
        self.assertFalse(summarize_audio(pred, trace, ids)["latency_thresholds_met"])
        trace[-1]["elapsed_seconds"] = float("nan")
        with self.assertRaises(ValueError):
            summarize_audio(pred, trace, ids)

    def test_converted_checkpoint_rejects_changed_files_and_wrong_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, entry, _ = test_asr_hf_port.ASRHFPortTests().fixture(root)
            output = root / "converted"
            convert(source, output, entry)
            expected = {
                "repo_id": entry["base_model"],
                "revision": entry["base_revision"],
                "base_parameter_count": 22,
            }
            self.assertEqual(
                verify_checkpoint(output, expected, converted=True)[
                    "tensor_elements_conservative"
                ],
                22,
            )
            with self.assertRaises(ValueError):
                verify_checkpoint(
                    output, {**expected, "revision": "changed"}, converted=True
                )
            (output / "config.json").write_text(json.dumps({"changed": True}))
            with self.assertRaises(ValueError):
                verify_checkpoint(output, expected, converted=True)


if __name__ == "__main__":
    unittest.main()

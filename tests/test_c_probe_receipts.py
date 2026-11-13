import copy
import json
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from c_eval_text_fix import validate_context_receipt
from c_probe_receipts import file_hash, validate_identity, validated_transcripts


class ProbeReceiptTests(unittest.TestCase):
    def fixture(self, root):
        panel = root / "clips.jsonl"
        panel.write_text('{"clip":"demo.wav","source_id":"demo","turn":"current"}\n')
        request = {
            "id": "probe",
            "model_sha256": "model-digest",
            "wall_cap_seconds": 1800,
            "sample_watchdog_seconds": 50,
            "clip_list": str(panel),
            "clips_sha256": file_hash(panel),
            "inputs": {panel.name: {"path": str(panel), "sha256": file_hash(panel)}},
        }
        runtime = {
            "model_sha256": "model-digest",
            "gold_loaded": False,
            "gold_labels_loaded": False,
            "device": "cuda:0",
            "dtype": "float16",
            "wall_seconds": 100,
            "clips_sha256": file_hash(panel),
            "input_hashes": {panel.name: file_hash(panel)},
            "off": {"sample_seconds_max": 3},
            "context_bias": {"sample_seconds_max": 4},
        }
        return panel, request, runtime

    def test_model_panel_no_gold_and_budget_must_match_registration(self):
        with tempfile.TemporaryDirectory() as td:
            panel, request, runtime = self.fixture(Path(td))
            validate_identity(runtime, request)
            for change in [
                {"model_sha256": "different"},
                {"clips_sha256": "different"},
                {"gold_loaded": True},
                {"gold_loaded": None},
                {"dtype": "float32"},
                {"device": "cuda:1"},
                {"wall_seconds": float("nan")},
                {"wall_seconds": 1801},
            ]:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    validate_identity(runtime | change, request)
            panel.write_text("changed")
            with self.assertRaises(ValueError):
                validate_identity(runtime, request)

    def test_context_binds_all_runtime_inputs_and_both_watchdogs(self):
        with tempfile.TemporaryDirectory() as td:
            panel, request, runtime = self.fixture(Path(td))
            validate_identity(runtime, request, context=True)
            for change in [
                {"input_hashes": {}},
                {"gold_labels_loaded": True},
                {"off": {}},
                {"context_bias": {"sample_seconds_max": 51}},
            ]:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    validate_identity(runtime | change, request, context=True)
            panel.write_text("changed")
            with self.assertRaises(ValueError):
                validate_identity(runtime, request, context=True)

    def test_transcript_rejects_tampering_duplicates_and_source_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            panel, _, _ = self.fixture(root)
            manifest = [json.loads(panel.read_text())]
            transcript = root / "off.jsonl"
            row = manifest[0] | {"text": "invented words"}

            def write(rows):
                transcript.write_text("".join(json.dumps(r) + "\n" for r in rows))
                return {"clips": len(rows), "empty": 0, "sha256": file_hash(transcript)}

            receipt = write([row])
            self.assertEqual(
                validated_transcripts(transcript, receipt, manifest),
                {"demo.wav": "invented words"},
            )
            transcript.write_text(transcript.read_text() + "\n")
            with self.assertRaises(ValueError):
                validated_transcripts(transcript, receipt, manifest)
            for rows in [
                [row, row],
                [row | {"source_id": "other"}],
                [row | {"turn": "history"}],
                [row | {"text": ""}],
            ]:
                receipt = write(rows)
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    validated_transcripts(transcript, receipt, manifest)

    def test_context_scoring_cannot_skip_control_or_receipt(self):
        args = Namespace(
            candidate_transcripts=Path("candidate"),
            control_transcripts=Path("control"),
            probe_receipt=Path("receipt"),
        )
        for field in ["candidate_transcripts", "control_transcripts", "probe_receipt"]:
            incomplete = copy.copy(args)
            setattr(incomplete, field, None)
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_context_receipt(incomplete)

    def test_collected_context_pair_is_checked_before_gold_scoring(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            panel, request, runtime = self.fixture(root)
            request.update(id="C5-context-bias534-v1", leak_check="pass")
            request_file = root / "request.json"
            request_file.write_text(json.dumps({"gpu_requests": [request]}))
            for name in ("off", "context_bias"):
                dest = root / f"{name}.jsonl"
                row = json.loads(panel.read_text()) | {"text": f"invented {name}"}
                dest.write_text(json.dumps(row) + "\n")
                runtime[name].update(clips=1, empty=0, sha256=file_hash(dest))
            receipt = root / "metrics.json"
            receipt.write_text(json.dumps(runtime))
            args = Namespace(
                candidate_transcripts=root / "context_bias.jsonl",
                control_transcripts=root / "off.jsonl",
                probe_receipt=receipt,
                request_file=request_file,
                manifest=panel,
            )
            self.assertEqual(
                validate_context_receipt(args)["runtime_receipt_sha256"],
                file_hash(receipt),
            )
            args.control_transcripts = args.candidate_transcripts
            with self.assertRaises(ValueError):
                validate_context_receipt(args)


if __name__ == "__main__":
    unittest.main()

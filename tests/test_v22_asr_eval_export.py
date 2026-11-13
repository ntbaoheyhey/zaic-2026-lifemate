import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v22_asr_eval_export import export_for_eval
from v22_asr_pair import digest


class EvaluationExportTests(unittest.TestCase):
    def source(self, root, name="W-PM"):
        checkpoint = root / "screen" / "best"
        checkpoint.mkdir(parents=True)
        (checkpoint / "model.safetensors").write_bytes(b"source tensor fixture")
        selected = {
            "name": name,
            "kind": "qwen" if name == "Q-X" else "whisper",
            "repo": "eligible-original",
            "revision": "fixed-original-revision",
            "epoch": 3,
            "cer": 0.08,
            "local_score_sha256": "local-heldout-score",
        }
        best = {
            "mode": "screen",
            "candidate": name,
            "repo": selected["repo"],
            "revision": selected["revision"],
            "epoch": 3,
            "cer": 0.08,
            "clips": 534,
            "train_clips": 4502,
        }
        receipt = checkpoint.parent / "best.json"
        receipt.write_text(json.dumps(best))
        selected["best_receipt_sha256"] = digest(receipt)
        return checkpoint, selected

    def tiny_export(self, source, output):
        output.mkdir(parents=True)
        header = json.dumps(
            {"layer.weight": {"dtype": "F16", "shape": [2, 3], "data_offsets": [0, 12]}}
        ).encode()
        (output / "model.safetensors").write_bytes(
            struct.pack("<Q", len(header)) + header + b"\0" * 12
        )
        (output / "config.json").write_text("{}")

    def test_saved_inference_files_have_independent_pins_and_no_promotion(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            checkpoint, selected = self.source(root)
            output = root / "inference"
            with patch(
                "v22_asr_eval_export.whisper_export", side_effect=self.tiny_export
            ):
                record = export_for_eval(checkpoint, selected, output)
            self.assertEqual(record["status"], "EXPORTED_B3_VERDICT_PENDING")
            self.assertEqual(record["purpose"], "heldout-evaluation")
            self.assertEqual(record["parameters_conservative"], 6)
            self.assertNotEqual(
                record["files_sha256"]["model.safetensors"],
                record["checkpoint_sha256"]["model.safetensors"],
            )
            for name, pin in record["files_sha256"].items():
                self.assertEqual(digest(output / name), pin)
                self.assertEqual(
                    (output / name).stat().st_size, record["files_bytes"][name]
                )
            self.assertNotIn("export.json", record["files_sha256"])
            self.assertEqual(json.loads((output / "export.json").read_text()), record)
            with self.assertRaisesRegex(ValueError, "overwrite"):
                export_for_eval(checkpoint, selected, output)

    def test_changed_identity_and_receipt_cannot_create_export(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            checkpoint, selected = self.source(root)
            output = root / "inference"
            with patch("v22_asr_eval_export.whisper_export") as convert:
                with self.assertRaisesRegex(ValueError, "identity"):
                    export_for_eval(
                        checkpoint, {**selected, "revision": "different"}, output
                    )
                (checkpoint.parent / "best.json").write_text("{}")
                with self.assertRaisesRegex(ValueError, "receipt changed"):
                    export_for_eval(checkpoint, selected, output)
                convert.assert_not_called()
            self.assertFalse(output.exists())

    def test_qwen_requires_exact_initialization_before_merging(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            checkpoint, selected = self.source(root, "Q-X")
            base = root / "base"
            base.mkdir()
            (base / "model.safetensors").write_bytes(b"wrong base")
            with patch("v22_asr_eval_export.qwen_merge") as merge:
                with self.assertRaisesRegex(ValueError, "pinned ASR2 base"):
                    export_for_eval(checkpoint, selected, root / "inference")
                with self.assertRaisesRegex(ValueError, "initialization changed"):
                    export_for_eval(checkpoint, selected, root / "inference", base)
                merge.assert_not_called()

            receipt = checkpoint.parent / "best.json"
            best = json.loads(receipt.read_text())
            best["initial_weights_sha256"] = digest(base / "model.safetensors")
            receipt.write_text(json.dumps(best))
            selected["best_receipt_sha256"] = digest(receipt)
            with patch(
                "v22_asr_eval_export.qwen_merge",
                side_effect=lambda base, source, output: self.tiny_export(
                    source, output
                ),
            ) as merge:
                record = export_for_eval(checkpoint, selected, root / "inference", base)
                merge.assert_called_once_with(base, checkpoint, root / "inference")
            self.assertEqual(record["kind"], "qwen")
            self.assertEqual(record["name"], "Q-X")


if __name__ == "__main__":
    unittest.main()

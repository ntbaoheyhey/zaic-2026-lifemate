import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v22_asr_screen_report import measure_collection, report


def measurement(epoch, cer, model="W-PM", lost=5):
    return {
        "model": model,
        "epoch": epoch,
        "job": "screen",
        "clips": 534,
        "cer": cer,
        "name_slots_lost": lost,
        "number_slots_lost": 2,
        "decode_seconds_per_clip": 0.5,
        "decode_seconds_per_sample": 1.8,
        "passes_screen": cer <= 0.09,
        "measurements": {"fixture": True},
    }


class ScreenReportTests(unittest.TestCase):
    def source(self, root, status="ERROR"):
        (root / "collection.json").write_text(
            json.dumps(
                {
                    "job": "screen",
                    "remote_status": status,
                    "model_weights_downloaded": False,
                }
            )
        )
        candidate = root / "asr-screen/W-PM"
        candidate.mkdir(parents=True)
        for epoch in (1, 2):
            (candidate / f"epoch-{epoch:02d}-transcripts.jsonl").touch()
        (candidate / "best.json").write_text(
            json.dumps(
                {
                    "mode": "screen",
                    "candidate": "W-PM",
                    "epoch": 1,
                    "clips": 534,
                    "train_clips": 4502,
                    "cer": 0.08,
                    "repo": "released",
                    "revision": "pinned",
                }
            )
        )
        return candidate

    def measured(self, *args):
        return measurement(args[-2], 0.08 if args[-2] == 1 else 0.07)

    def test_terminal_error_keeps_only_a_saved_checkpoint_eligible(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.source(root)
            with patch("v22_asr_screen_report.score", side_effect=self.measured):
                rows, retained = measure_collection("data", "manifest", root)
                self.assertEqual(
                    (rows, retained), measure_collection("data", "manifest", root)
                )
            markdown, selection = report(rows, retained)
            self.assertEqual(len(rows), 2)
            self.assertEqual(selection["selected"]["epoch"], 1)
            self.assertIn("7.0000%", markdown)
            self.assertIn("does not mark B2 complete", markdown)

    def test_running_output_and_changed_receipt_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidate = self.source(root, "RUNNING")
            with self.assertRaisesRegex(ValueError, "terminal"):
                measure_collection("data", "manifest", root)
            (root / "collection.json").write_text(
                json.dumps(
                    {
                        "job": "screen",
                        "remote_status": "COMPLETE",
                        "model_weights_downloaded": False,
                    }
                )
            )
            best_path = candidate / "best.json"
            best = json.loads(best_path.read_text())
            best["cer"] = 0.03
            best_path.write_text(json.dumps(best))
            with (
                patch("v22_asr_screen_report.score", side_effect=self.measured),
                self.assertRaisesRegex(ValueError, "matching local score"),
            ):
                measure_collection("data", "manifest", root)

    def test_duplicate_measurements_and_second_candidate_threshold(self):
        first = measurement(2, 0.07)
        near = measurement(1, 0.079, "W-PL")
        far = measurement(1, 0.081, "W-T")
        _, selected = report([first, near, far], [first, near, far])
        self.assertEqual(selected["second"]["model"], "W-PL")
        _, selected = report([first, far], [first, far])
        self.assertIsNone(selected["second"])
        with self.assertRaisesRegex(ValueError, "twice"):
            report([first, first], [first])

    def test_nonpassing_results_are_reported_without_selection(self):
        row = measurement(1, 0.17)
        markdown, selected = report([row], [row])
        self.assertIn("FAIL", markdown)
        self.assertIsNone(selected["selected"])


if __name__ == "__main__":
    unittest.main()

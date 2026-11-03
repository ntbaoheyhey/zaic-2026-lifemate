import unittest

import test_asr_slot_audit
from audio_gap import asr_measurements, loss_group, surface_counts, surface_summary


class AudioGapTests(unittest.TestCase):
    def test_current_history_metrics_and_slots_are_separate(self):
        row, catalog = test_asr_slot_audit.ASRSlotAuditTests().fixture()
        trace = {
            "id": row["id"],
            "asr_segments": [
                {
                    "audio": "first.wav",
                    "text": "người nhận Minh Anh",
                    "elapsed_seconds": 1,
                },
                {"audio": "last.wav", "text": "gửi ba hộp", "elapsed_seconds": 2},
            ],
        }
        summary, losses, _ = asr_measurements([row], [trace], catalog)
        self.assertEqual(summary["surface"]["current"]["cer"], 0)
        self.assertGreater(summary["surface"]["history"]["cer"], 0)
        self.assertFalse(losses[row["id"]]["current"])
        self.assertEqual(len(losses[row["id"]]["history"]), 1)
        self.assertEqual(summary["timing"]["duplicate_calls_within_sample"], 0)
        self.assertEqual(summary["timing"]["per_sample_p95_seconds"], 3)
        self.assertEqual(summary["slots"]["name-or-other-text"]["gold_absent"], 1)

    def test_missing_audio_is_reported_not_gold_filled(self):
        row, catalog = test_asr_slot_audit.ASRSlotAuditTests().fixture()
        summary, losses, _ = asr_measurements(
            [row], [{"id": row["id"], "asr_segments": []}], catalog
        )
        self.assertEqual(summary["missing_turns"], {"history": 1, "current": 1})
        self.assertTrue(losses[row["id"]]["missing_transcripts"])
        with self.assertRaises(ValueError):
            asr_measurements([row], [], catalog)

    def test_primary_group_is_exclusive_with_observable_timeout_first(self):
        gold, audio = {"predicted_calls": 1}, {"predicted_calls": 0, "timed_out": True}
        loss = {"current": [1], "history": [2]}
        self.assertEqual(loss_group(gold, audio, loss), "c_audio_only_timeout")
        audio["timed_out"] = False
        self.assertEqual(loss_group(gold, audio, loss), "a_current_entity_lost")
        loss["current"] = []
        self.assertEqual(loss_group(gold, audio, loss), "d_history_entity_lost")
        loss["history"] = []
        self.assertEqual(loss_group(gold, audio, loss), "b_audio_no_calls")
        audio["predicted_calls"] = 1
        self.assertEqual(loss_group(gold, audio, loss), "e_other")

    def test_surface_normalizes_case_and_punctuation_but_not_numbers(self):
        self.assertEqual(
            surface_summary(surface_counts("XIN chào!", "xin chào"))["wer"], 0
        )
        self.assertEqual(surface_summary(surface_counts("ba hộp", "3 hộp"))["wer"], 0.5)

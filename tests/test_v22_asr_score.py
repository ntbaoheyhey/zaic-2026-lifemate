import copy
import unittest

from v22_asr_score import choose, passes, transcript_traces


class ScoreTests(unittest.TestCase):
    def test_screen_uses_only_the_authorized_alternatives(self):
        self.assertTrue(passes(0.09, 26))
        self.assertTrue(passes(0.11, 5))
        self.assertFalse(passes(0.110001, 0))
        self.assertFalse(passes(0.090001, 6))

    def test_ties_use_slots_then_speed_and_failed_candidates_do_not_win(self):
        def row(model, cer, names, speed, passed=True):
            return {
                "model": model,
                "cer": cer,
                "name_slots_lost": names,
                "number_slots_lost": 1,
                "decode_seconds_per_clip": speed,
                "passes_screen": passed,
                "epoch": 1,
            }

        a, b = row("A", 0.08, 3, 1), row("B", 0.085, 2, 2)
        self.assertEqual(choose([a, b])["model"], "B")
        c = row("C", 0.08501, 0, 0.1)
        self.assertEqual(choose([a, b, c])["model"], "B")
        b["name_slots_lost"] = 3
        self.assertEqual(choose([a, b])["model"], "A")
        a["passes_screen"] = b["passes_screen"] = False
        self.assertIsNone(choose([a, b]))
        self.assertEqual(choose([a, b], passing_only=False)["model"], "A")

    def fixture(self):
        refs = [
            {"clip": f"c{i}", "source_id": "train_one", "turn": i, "fold": 0}
            for i in range(2)
        ]
        observed = [{**r, "text": "text", "elapsed_seconds": 0.5} for r in refs]
        return refs, observed

    def test_duplicate_missing_foreign_or_misassigned_audio_cannot_score(self):
        refs, rows = self.fixture()
        for invalid in (rows[:1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                transcript_traces(refs, invalid)
        for key, value in (
            ("clip", "foreign"),
            ("source_id", "other"),
            ("turn", "current"),
            ("fold", 1),
        ):
            invalid = copy.deepcopy(rows)
            invalid[0][key] = value
            with self.assertRaises(ValueError):
                transcript_traces(refs, invalid)

    def test_timing_is_batch_duration_and_empty_text_is_scored_not_hidden(self):
        refs, rows = self.fixture()
        rows[0]["text"] = ""
        result = transcript_traces(refs, rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["asr_seconds"], 1)
        self.assertEqual(result[0]["asr_segments"][0]["text"], "")
        for seconds in (-1, float("nan"), float("inf")):
            rows[0]["elapsed_seconds"] = seconds
            with self.assertRaises(ValueError):
                transcript_traces(refs, rows)


if __name__ == "__main__":
    unittest.main()

import copy
import math
import unittest

from v21_training import PROBE_RULE, heldout_exclusion, select, update_loss
from v2010_stable import groups


class ProbeSelectionTests(unittest.TestCase):
    def test_t100_and_duplicate_transcripts_are_excluded_before_preparation(self):
        panels = {
            name: [f"{name}-{i}" for i in range(count)]
            for name, count in {"A152": 152, "H150": 150, "T100": 100}.items()
        }
        original = [
            {"id": sid, "audio_text": sid}
            for ids in panels.values()
            for sid in ids
        ]
        original += [
            {"id": "duplicate", "audio_text": "  t100-0  "},
            {"id": "clean", "audio_text": "Different request"},
        ]
        excluded = heldout_exclusion(panels, original)
        self.assertEqual(len(excluded), 403)
        self.assertIn("duplicate", excluded)
        self.assertNotIn("clean", excluded)
        with self.assertRaisesRegex(ValueError, "complete"):
            heldout_exclusion({k: v for k, v in panels.items() if k != "T100"}, original)

    def quality(self, score, timeouts=0):
        return {"complete": True, "expected": 20, "score": score, "timeouts": timeouts}

    def test_two_relative_drops_stop_but_one_drop_and_low_absolute_scores_do_not(self):
        state = {"sources_seen": 240, "last200_mean_loss": 1.0}
        first = select([], self.quality(20), "first", state)
        self.assertEqual(first["guard_status"], "CONTINUE")
        second = select(
            first["probe_history"],
            self.quality(14),
            "second",
            {**state, "sources_seen": 480},
        )
        self.assertEqual(second["guard_status"], "CONTINUE")
        third = select(
            second["probe_history"],
            self.quality(14.9),
            "third",
            {**state, "sources_seen": 720},
        )
        self.assertEqual(third["stop_reason"], "two-consecutive-low-probes")
        self.assertEqual(third["best_probe"]["job"], "first")
        self.assertEqual(len(third["retained_jobs"]), 2)

    def test_equality_at_relative_floor_is_not_a_low_probe(self):
        state = {"sources_seen": 240}
        first = select([], self.quality(80), "first", state)
        second = select(first["probe_history"], self.quality(60), "second", state)
        third = select(second["probe_history"], self.quality(59), "third", state)
        self.assertEqual(third["guard_status"], "CONTINUE")

    def test_latest_does_not_replace_the_best_and_close_second_is_evaluated(self):
        state = {"sources_seen": 240}
        result = select([], self.quality(70), "first", state)
        result = select(result["probe_history"], self.quality(68), "second", state)
        result = select(result["probe_history"], self.quality(55), "latest", state)
        self.assertEqual(result["best_probe"]["job"], "first")
        self.assertEqual(result["second_probe"]["job"], "second")
        self.assertTrue(result["second_a152_required"])
        self.assertEqual(result["retained_jobs"], ["first", "second", "latest"])
        with self.assertRaisesRegex(ValueError, "twice"):
            select(result["probe_history"], self.quality(99), "latest", state)

    def test_eight_timeouts_stop_but_seven_do_not(self):
        for count, expected in [(7, "CONTINUE"), (8, "STOP")]:
            result = select(
                [], self.quality(65, count), str(count), {"sources_seen": 240}
            )
            self.assertEqual(result["guard_status"], expected)

    def test_noisy_loss_does_not_use_a_running_minimum(self):
        state = {"sources_seen": 240}
        self.assertFalse(update_loss(state, [1.0] * 200))
        state["sources_seen"] = 480
        self.assertFalse(update_loss(state, [0.1] * 200))
        state["sources_seen"] = 720
        self.assertFalse(update_loss(state, [1.4] * 200))
        self.assertEqual(state["first_checkpoint_loss"], 1.0)
        state["sources_seen"] = 960
        self.assertFalse(update_loss(state, [3.0] * 200))
        self.assertTrue(update_loss(state, [3.01] * 200))

    def test_nonfinite_loss_stops_before_first_checkpoint(self):
        for value in [math.nan, math.inf, -math.inf]:
            self.assertTrue(update_loss({"sources_seen": 4}, [value]))

    def test_checkpoint_boundaries_preserve_exact_optimizer_resume_positions(self):
        for accumulation in (4, 16):
            first = groups(721, 0, accumulation, PROBE_RULE["sources"])
            second = groups(721, 240, accumulation, PROBE_RULE["sources"])
            self.assertEqual(
                [p for group in first + second for p in group], list(range(480))
            )
            tail = groups(721, 720, accumulation, PROBE_RULE["sources"])
            self.assertEqual(tail, [[720]])

    def test_loss_state_resume_keeps_the_first_reference(self):
        state = {"sources_seen": 240}
        update_loss(state, [2.0] * 200)
        resumed = copy.deepcopy(state)
        for target in (state, resumed):
            target["sources_seen"] = 480
            update_loss(target, [2.7] * 200)
        self.assertEqual(state, resumed)
        self.assertFalse(state["loss_guard_stop"])


if __name__ == "__main__":
    unittest.main()

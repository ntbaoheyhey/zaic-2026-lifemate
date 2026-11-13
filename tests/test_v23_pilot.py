import copy
import unittest

from v23_pilot import configure, verdict


def panels(audio=48, empty=60, h20=65, hold=40, sources=3336):
    return {
        name: {
            "value": value,
            "empty": empty,
            "complete": True,
            "sources_seen": sources,
            "asr": "fixture-asr",
            "watchdog_seconds": 50,
        }
        for name, value in [("A152", audio), ("H20", h20), ("SYNTH_HOLD", hold)]
    }


class PilotTests(unittest.TestCase):
    def test_bound_preserves_recipe_schedule_and_resume(self):
        original = {
            "training": True,
            "smoke": False,
            "hard_wall_seconds": 39600,
            "config": {"arm": {"learning_rate": 2.5e-5}, "planned_updates": 3108},
            "resume": {"next_position": {"sources_seen": 3216, "cursor": 3216}},
        }
        before = copy.deepcopy(original)
        result = configure(original, synth_hold=True)
        self.assertEqual(original, before)
        self.assertEqual(result["hard_wall_seconds"], 5400)
        self.assertEqual(result["pilot"]["max_sources"], 120)
        self.assertEqual(result["resume"], original["resume"])
        self.assertEqual(result["config"]["planned_updates"], 3108)
        self.assertEqual(result["config"]["arm"], original["config"]["arm"])
        self.assertEqual(
            set(result["config"]["pilot_panels"]), {"A152", "H20", "SYNTH_HOLD"}
        )
        with self.assertRaises(ValueError):
            configure(original, seconds=7201)

    def test_synthetic_gain_cannot_hide_audio_or_empty_regression(self):
        control = panels()
        self.assertEqual(verdict("F4syn", panels(hold=50), control)["value"], "pass")
        for candidate in [
            panels(hold=49.9),
            panels(hold=60, audio=46.9),
            panels(hold=60, empty=63),
        ]:
            self.assertEqual(verdict("F4syn", candidate, control)["value"], "fail")

    def test_h20_alone_never_passes_and_missing_or_unmatched_is_not_a_verdict(self):
        control = panels()
        self.assertEqual(
            verdict("F4w", panels(audio=47.4, h20=100), control)["value"], "fail"
        )
        self.assertEqual(
            verdict("F4w", {"H20": control["H20"]}, control)["status"], "INCOMPLETE"
        )
        with self.assertRaisesRegex(ValueError, "sources must match"):
            verdict("F4w", panels(sources=3335), control)
        with self.assertRaisesRegex(ValueError, "reference sources"):
            verdict("D1", panels(sources=120), reference_h20=panels(sources=480)["H20"])

    def test_fresh_pilot_requires_all_three_thresholds(self):
        reference = panels(sources=120)["H20"]
        self.assertEqual(
            verdict(
                "D1",
                panels(audio=47.32, empty=68, h20=55, sources=120),
                reference_h20=reference,
            )["value"],
            "pass",
        )
        self.assertEqual(
            verdict("D1", panels(audio=47.31, sources=120), reference_h20=reference)[
                "value"
            ],
            "fail",
        )


if __name__ == "__main__":
    unittest.main()

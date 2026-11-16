import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_continue import continuation
from v22_training import fingerprint, sha
from v23_pilot import configure, continue_passed_pilot, verdict

from lifemate.run_io import atomic_json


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

    def test_user_hold_floor_preserves_audio_and_empty_gates(self):
        control = panels(hold=91.8)
        self.assertEqual(verdict("F4syn", panels(hold=91.8), control)["value"], "pass")
        for candidate in [
            panels(hold=91.79),
            panels(hold=98.3, audio=46.9),
            panels(hold=98.3, empty=63),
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


class PilotContinuationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.plan = {
            "job": "pilot-job",
            "training": True,
            "smoke": False,
            "pilot": {"max_sources": 120},
            "hard_wall_seconds": 5400,
            "config": {
                "arm": {"epochs": 3, "time_cap_hours": 33},
                "pool_pins": {"GOLD_ALL": "fixed-pool"},
                "planned_updates": 3108,
                "charged_seconds": 39000,
                "pilot_panels": ["H20", "A152", "SYNTH_HOLD"],
                "synth_hold_bundle": "fixed-hold",
            },
        }
        config = self.plan["config"]
        state = {
            "epoch": 0,
            "cursor": 3336,
            "sources_seen": 3336,
            "fingerprint": fingerprint(config["arm"], config["pool_pins"]),
        }
        checkpoint = self.root / "fit/checkpoints/latest"
        atomic_json(checkpoint / "training.json", {"state": state})
        atomic_json(self.root / "fit/latest.json", {**state, "checkpoint": "latest"})
        atomic_json(
            checkpoint / "resume-receipt.json",
            {
                "fingerprint": state["fingerprint"],
                "next_position": {
                    k: state[k] for k in ("epoch", "cursor", "sources_seen")
                },
                "files_sha256": {"training.json": sha(checkpoint / "training.json")},
            },
        )
        atomic_json(self.root / "wall-result.json", {"elapsed_seconds": 4800})
        self.decision = verdict("F4w", panels(), panels())

    def test_pass_spends_remaining_segment_without_restarting_or_shortening_schedule(
        self,
    ):
        before = copy.deepcopy(self.plan)
        result = continue_passed_pilot(self.plan, self.root, "long-job", self.decision)
        self.assertEqual(self.plan, before)
        self.assertNotIn("pilot", result)
        self.assertNotIn("pilot_panels", result["config"])
        self.assertEqual(result["resume"]["parent_job"], "pilot-job")
        self.assertEqual(result["resume"]["next_position"]["sources_seen"], 3336)
        self.assertEqual(result["hard_wall_seconds"] + 4800, 39600)
        self.assertEqual(result["config"]["charged_seconds"], 43800)
        for key in ("arm", "pool_pins", "planned_updates", "synth_hold_bundle"):
            self.assertEqual(result["config"][key], before["config"][key])

    def test_missing_or_failed_measurement_cannot_start_a_long_run(self):
        for decision in (
            verdict("F4w", {"H20": panels()["H20"]}, panels()),
            verdict("F4w", panels(audio=46), panels()),
            {"status": "COMPLETE", "value": "pass", "checks": {}},
        ):
            with (
                self.subTest(decision=decision),
                self.assertRaisesRegex(ValueError, "verdict"),
            ):
                continue_passed_pilot(self.plan, self.root, "long-job", decision)

    def test_repeated_continuations_share_the_original_segment_budget(self):
        first = continue_passed_pilot(self.plan, self.root, "long-job", self.decision)
        original = copy.deepcopy(first)
        atomic_json(self.root / "wall-result.json", {"elapsed_seconds": 7200})
        second = continuation(first, self.root, "resumed-long-job")
        self.assertEqual(first, original)
        self.assertEqual(second["hard_wall_seconds"], 39600 - 4800 - 7200)
        self.assertEqual(second["config"]["charged_seconds"], 51000)
        self.assertEqual(second["resume"]["parent_job"], "long-job")
        self.assertEqual(second["config"]["pool_pins"], first["config"]["pool_pins"])
        self.assertEqual(
            second["config"]["planned_updates"], first["config"]["planned_updates"]
        )
        atomic_json(self.root / "wall-result.json", {"elapsed_seconds": 3600})
        third = continuation(second, self.root, "resumed-again")
        self.assertEqual(third["hard_wall_seconds"], 39600 - 4800 - 7200 - 3600)
        self.assertEqual(
            third["pilot_continuation"]["continuation_elapsed_seconds"], 10800
        )
        atomic_json(self.root / "wall-result.json", {"elapsed_seconds": 24000})
        with self.assertRaisesRegex(ValueError, "segment time cap"):
            continuation(third, self.root, "over-budget")

    def test_invalid_continuation_budget_cannot_add_time(self):
        first = continue_passed_pilot(self.plan, self.root, "long-job", self.decision)
        atomic_json(self.root / "wall-result.json", {"elapsed_seconds": 120})
        for field, value in (
            ("segment_seconds", 39601),
            ("pilot_elapsed_seconds", -1),
            ("continuation_elapsed_seconds", -1),
            ("continuation_elapsed_seconds", float("nan")),
        ):
            invalid = copy.deepcopy(first)
            invalid["pilot_continuation"][field] = value
            with (
                self.subTest(field=field, value=value),
                self.assertRaisesRegex(ValueError, "budget"),
            ):
                continuation(invalid, self.root, "invalid")

    def test_changed_cursor_and_exhausted_budget_are_rejected(self):
        path = self.root / "fit/latest.json"
        latest = json.loads(path.read_text())
        latest["cursor"] = 0
        atomic_json(path, latest)
        with self.assertRaisesRegex(ValueError, "cursor"):
            continue_passed_pilot(self.plan, self.root, "long-job", self.decision)
        atomic_json(self.root / "wall-result.json", {"elapsed_seconds": 39600})
        with self.assertRaisesRegex(ValueError, "time cap"):
            continue_passed_pilot(self.plan, self.root, "long-job", self.decision)


if __name__ == "__main__":
    unittest.main()

"""Reject mismatched reference stacks and preserve the user ranking order."""

import copy
import unittest

from v26a_measure import OVERLAYS
from v26a_public_results import (
    checkpoint_pilot_gate,
    match_reference,
    rank_measurements,
    validate_bindings,
)


class PublicResultsTest(unittest.TestCase):
    def test_early_public_ranking_rejects_a_different_pilot_or_cursor(self):
        training = {"mode": "pilot", "job": "pilot-f"}
        gate = {"verdict": "PASS", "value": 86.2}
        pilot = {
            "job": "pilot-f",
            "sources_seen": 352,
            "collection_sha256": "collection",
            "plan_sha256": "plan",
            "pilot_gate": gate,
        }
        checkpoint = {
            "mode": "pilot",
            "job": "pilot-f",
            "sources_seen": 352,
            "collection_sha256": "collection",
            "source_plan_sha256": "plan",
            "pilot_score_sha256": "score",
            "pilot_gate": gate,
        }
        self.assertEqual(
            checkpoint_pilot_gate(training, checkpoint, pilot, "score"), gate
        )
        for change in (
            {"mode": "mid"},
            {"job": "other"},
            {"sources_seen": 360},
            {"collection_sha256": "other"},
            {"source_plan_sha256": "other"},
            {"pilot_score_sha256": "other"},
            {"pilot_gate": {"verdict": "FAIL"}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                checkpoint_pilot_gate(training, checkpoint | change, pilot, "score")

    def test_bindings_accept_both_lane_receipt_shapes_and_reject_changed_inputs(self):
        plan = {
            "pins": {"spec.json": "new-spec", "reference.json": "new-reference"},
            "v26_input_binding": {
                "spec_sha256": "old-spec",
                "reference_sha256": "old-ref",
            },
        }
        pre = {
            "index": 0,
            "original_manifest_sha256": "original-input",
            "bound_manifest_sha256": "bound-input",
            "input_file_pins_unchanged": True,
        }
        actual = {
            **pre,
            "original_contract": plan["v26_input_binding"],
            "bound_contract": {
                "spec_sha256": "new-spec",
                "reference_sha256": "new-reference",
            },
        }
        validate_bindings(plan, [pre], [actual])
        validate_bindings(plan, [actual], [actual])
        for change in (
            {"bound_manifest_sha256": "other-data"},
            {"bound_contract": {"spec_sha256": "parent"}},
            {"original_contract": {}},
            {"input_file_pins_unchanged": False},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_bindings(plan, [pre], [actual | change])

    def test_f4_reference_must_have_the_exact_flags_asr_and_source(self):
        candidate = (
            {"job": "v26a-public", "pins": dict.fromkeys(OVERLAYS, "code")},
            {},
            {
                "alpha": 1,
                "controller": {"date_table": True},
                "asr_sha256": {"model": "asr"},
                "base_sha256": {},
            },
            None,
        )
        reference = copy.deepcopy(candidate)
        reference[0]["job"] = "v26d-reference"
        reference[2]["adapter_directory"] = "checkpoints/c00006188/adapter"
        match_reference(candidate, reference)
        for key, value in (
            ("controller", {"date_table": False}),
            ("adapter_directory", "checkpoints/c00004554/adapter"),
            ("asr_sha256", {"model": "other"}),
        ):
            bad = copy.deepcopy(reference)
            bad[2][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                match_reference(candidate, bad)
        bad = copy.deepcopy(reference)
        bad[0]["pins"][OVERLAYS[0]] = "other-controller"
        with self.assertRaises(ValueError):
            match_reference(candidate, bad)

    def row(self, arm, empty, read_only, a152, suffix="final"):
        return {
            "status": "MEASURED_PRIVATE",
            "job": arm + "-" + suffix,
            "arm": arm,
            "a152": a152,
            "reference": {"sha256": "same-reference"},
            "controller_freeze_sha256": "same-flags",
            "kit_validation": {"kit_validation_exit": 0},
            "counters": {
                "samples": 634,
                "empty_then_ask": empty,
                "read_only_stops": read_only,
            },
            "public_score": None,
        }

    def test_counters_precede_a152_and_one_file_is_ranked_per_arm(self):
        rows = [
            self.row("G1a", 20, 50, 99),
            self.row("G1a", 19, 50, 85, "mid"),
            self.row("G1b", 19, 49, 84),
            self.row("G1c", 19, 49, 90),
        ]
        result = rank_measurements(rows)
        self.assertEqual(
            [r["job"] for r in result], ["G1c-final", "G1b-final", "G1a-mid"]
        )
        self.assertTrue(all(r["public_score"] is None for r in result))
        self.assertEqual([r["rank"] for r in result], [1, 2, 3])

    def test_incomplete_measurements_and_mixed_references_are_not_ranked(self):
        row = self.row("G1a", 19, 49, 90)
        for change in (
            {"status": "RUNNING"},
            {"a152": float("nan")},
            {"kit_validation": {"kit_validation_exit": 1}},
            {"counters": {**row["counters"], "samples": 633}},
            {"counters": {**row["counters"], "empty_then_ask": None}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                rank_measurements([row | change])
        for change in ({"reference": {}}, {"controller_freeze_sha256": "other"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                rank_measurements([row, row | change])


if __name__ == "__main__":
    unittest.main()

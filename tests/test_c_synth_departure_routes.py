"""Departure filters must preserve stop scope, ordering and optional arguments."""

import copy
import importlib
import unittest
from pathlib import Path
from unittest.mock import patch


class DepartureRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        bank_dir = root / "work/c-synth/c35-banks"
        if not bank_dir.exists():
            raise unittest.SkipTest("C departure-route banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(bank_dir)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_departure_routes")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, filtered, count, seed=4500000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "public_transit",
            "syn-c-c99-000301" if filtered else "syn-c-c99-000300", seed,
            self.templates, route_filter=filtered, match_count=count,
            fixture_sid="syn-c-c99-000300", wording_seed=seed + int(filtered),
        )

    def test_all_six_cells_replay_and_exclude_the_other_stop(self):
        for seed in range(4500000, 4500020):
            for count in range(3):
                all_routes, filtered = self.row(False, count, seed), self.row(True, count, seed)
                self.assertEqual(all_routes["environment"], filtered["environment"])
                self.assertEqual(all_routes["state_hash_final"], filtered["state_hash_final"])
                self.assertEqual(all_routes["meta"]["contrast_group"], filtered["meta"]["contrast_group"])
                for row, length in ((all_routes, 4 + count), (filtered, count)):
                    calls = row["label"]["tool_calls"]
                    self.assertEqual(len(calls), 1)
                    self.assertEqual(calls[0]["name"], "public_transit.next_departures")
                    results = row["label"]["tool_results"][0]["departures"]
                    self.assertEqual(len(results), length)
                    self.assertTrue(all(d["stop"] == calls[0]["arguments"]["stop"] for d in results))
                    self.assertEqual([d["time"] for d in results], sorted(d["time"] for d in results))
                    self.assertNotIn("08:01", [d["time"] for d in results])
                    env, before, _ = self.runtime.replay(row)
                    self.assertEqual(env.get_state(), before)
                    self.assertTrue(self.validator.worker((self.runtime.render(row), "trainer"))["pass"])
                filtered_results = filtered["label"]["tool_results"][0]["departures"]
                self.assertTrue(all(d["route"] == filtered["meta"]["departure_routes"]["selected_route_id"] for d in filtered_results))
                self.assertTrue(all(d in all_routes["label"]["tool_results"][0]["departures"] for d in filtered_results))

    def test_optional_route_is_absent_and_named_route_survives(self):
        all_routes, filtered = self.row(False, 0), self.row(True, 0)
        self.assertEqual(set(all_routes["label"]["tool_calls"][0]["arguments"]), {"stop"})
        args = filtered["label"]["tool_calls"][0]["arguments"]
        self.assertEqual(set(args), {"stop", "route"})
        for value in args.values():
            self.assertIn(value, filtered["audio_text"])
            self.assertIn(value, filtered["meta"]["locked_spoken_slots"])
        self.assertEqual(filtered["label"]["tool_results"][0]["departures"], [])

    def test_wording_cannot_choose_the_route_or_result(self):
        banks = copy.deepcopy(self.banks)
        for mode in ("all", "filtered"):
            banks["public_transit"]["departure_routes"][mode] = [
                "Nha bạn, " + text for text in banks["public_transit"]["departure_routes"][mode]
            ]
        for filtered in (False, True):
            row, changed = self.row(filtered, 2), self.row(filtered, 2, banks=banks)
            self.assertNotEqual(row["audio_text"], changed["audio_text"])
            for key in ("label", "environment", "state_hash_final"):
                self.assertEqual(row[key], changed[key])

    def test_schema_with_required_route_fails_closed(self):
        changed = copy.deepcopy(self.runtime.SPECS["public_transit.next_departures"])
        changed["parameters"]["required"].append("route")
        with (
            patch.dict(self.runtime.SPECS, {"public_transit.next_departures": changed}),
            self.assertRaisesRegex(ValueError, "remain optional"),
        ):
            self.row(False, 0)

    def test_invalid_match_count_fails(self):
        for count in (-1, 3):
            with self.assertRaisesRegex(ValueError, "zero/one/two"):
                self.row(True, count)

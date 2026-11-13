"""Independent ranking and state checks for secondary-choice fixtures."""

import copy
import importlib
import unittest
from pathlib import Path


class TiedChoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "work/c-synth/c27-banks"
        if not path.exists():
            raise unittest.SkipTest("Optional C secondary-ranking banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_tied_choice")
        cls.banks = cls.scenarios.banks_at(path)
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, case, known=False, banks=None, seed=3700000):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000927",
            seed,
            self.templates,
            case=case,
            known=known,
        )

    def test_eligibility_price_and_secondary_rank_with_exact_effects(self):
        for app in self.module.APPS:
            collection, _, _, capacity, arg = self.module.CHOICE_APPS[app]
            for case, expected in {
                "tie": 3,
                "price_first": 2,
                "unavailable_winner": 2,
                "none_eligible": None,
            }.items():
                for seed in (3700000, 3700001, 3700019):
                    pair = []
                    for known in (False, True):
                        with self.subTest(app=app, case=case, seed=seed, known=known):
                            row = self.row(app, case, known, seed=seed)
                            initial = row["environment"][app]
                            ids = {r["id"] for r in initial[collection]}
                            records = "sessions" if app == "parking" else "bookings"
                            self.assertTrue(
                                all(record[arg] in ids for record in initial[records])
                            )
                            check = self.validator.worker((row, "teammate"))
                            self.assertTrue(check["pass"], check)
                            calls = row["label"]["tool_calls"]
                            self.assertEqual(
                                len(calls), int(not known) + int(expected is not None)
                            )
                            env, before, _ = self.runtime.replay(row)
                            after = env.get_state()[app]
                            before = before[app]
                            if expected is None:
                                self.assertEqual(before, after)
                            else:
                                target = f"syn-c-c99-000927-rank-{expected}"
                                self.assertEqual(calls[-1]["arguments"][arg], target)
                                earlier = {r["id"]: r for r in before[collection]}
                                q = (
                                    1
                                    if app == "parking"
                                    else row["meta"]["selection_quantity"]
                                )
                                for record in after[collection]:
                                    old = earlier[record["id"]]
                                    self.assertEqual(
                                        record[capacity],
                                        old[capacity]
                                        - (q if record["id"] == target else 0),
                                    )
                                events = "sessions" if app == "parking" else "bookings"
                                self.assertEqual(
                                    len(after[events]), len(before[events]) + 1
                                )
                            pair.append(row)
                    self.assertEqual(
                        pair[0]["state_hash_final"], pair[1]["state_hash_final"]
                    )

    def test_result_order_and_wording_do_not_choose_target(self):
        for app in self.module.APPS:
            row = self.row(app, "tie")
            result = copy.deepcopy(row["label"]["tool_results"][0])
            collection = self.module.CHOICE_APPS[app][0]
            result[collection].reverse()
            chosen = self.module.select_observed(
                app,
                result,
                row["meta"]["selection_excluded"],
                row["meta"]["selection_quantity"],
            )
            self.assertTrue(chosen["id"].endswith("-rank-3"))
            banks = copy.deepcopy(self.banks)
            banks[app]["tied_choice"]["unknown"] = [
                "À, " + s for s in banks[app]["tied_choice"]["unknown"]
            ]
            changed = self.row(app, "tie", banks=banks)
            self.assertNotEqual(row["audio_text"], changed["audio_text"])
            for key in ("environment", "label", "state_hash_final"):
                self.assertEqual(row[key], changed[key])

    def test_unresolved_equal_rank_is_not_broken_by_id(self):
        row = self.row("train_bus_tickets", "tie")
        result = copy.deepcopy(row["label"]["tool_results"][0])
        candidates = {r["id"][-1]: r for r in result["trips"]}
        candidates["2"]["depart"] = candidates["3"]["depart"]
        with self.assertRaises(ValueError):
            self.module.select_observed(
                "train_bus_tickets",
                result,
                row["meta"]["selection_excluded"],
                row["meta"]["selection_quantity"],
            )


if __name__ == "__main__":
    unittest.main()

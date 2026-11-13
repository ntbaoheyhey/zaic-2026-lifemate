"""Current status, not prior intent or request wording, controls conditional writes."""

import copy
import importlib
import unittest
from pathlib import Path


class StatusGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "work/c-synth/c25-banks"
        if not path.exists():
            raise unittest.SkipTest("Optional C status wording banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_status_guard")
        cls.banks = cls.scenarios.banks_at(path)
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, mode, status, known, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000925",
            3500000,
            self.templates,
            mode=mode,
            known=known,
            status=status,
        )

    def test_status_outcomes_and_reuse_of_fresh_historical_observations(self):
        cases = [
            (
                "ecommerce",
                "cancel_order",
                {
                    "placed": True,
                    "shipping": True,
                    "delivered": False,
                    "cancelled": False,
                    "return_requested": False,
                },
            ),
            (
                "ecommerce",
                "request_return",
                {
                    "placed": False,
                    "shipping": False,
                    "delivered": True,
                    "cancelled": False,
                    "return_requested": False,
                },
            ),
            ("parking", "end_session", {"reserved": True, "ended": False}),
            ("train_bus_tickets", "cancel", {"confirmed": True, "cancelled": False}),
        ]
        for app, mode, statuses in cases:
            for status, should_write in statuses.items():
                versions = []
                for known in (False, True):
                    with self.subTest(app=app, mode=mode, status=status, known=known):
                        row = self.row(app, mode, status, known)
                        result = self.validator.worker((row, "teammate"))
                        self.assertTrue(result["pass"], result)
                        calls = row["label"]["tool_calls"]
                        self.assertEqual(len(calls), int(not known) + int(should_write))
                        if should_write:
                            self.assertEqual(calls[-1]["name"], app + "." + mode)
                            observed = (
                                row["history"][-1]["tool_results"]
                                if known
                                else row["label"]["tool_results"]
                            )[0]
                            collection = (
                                "orders"
                                if app == "ecommerce"
                                else "sessions"
                                if app == "parking"
                                else "bookings"
                            )
                            chosen_id = next(iter(calls[-1]["arguments"].values()))
                            self.assertIn(
                                chosen_id,
                                {record["id"] for record in observed[collection]},
                            )
                        env, before, _ = self.runtime.replay(row)
                        self.assertEqual(env.get_state() != before, should_write)
                        versions.append(row)
                self.assertEqual(
                    versions[0]["state_hash_final"], versions[1]["state_hash_final"]
                )

    def test_utterance_changes_do_not_choose_status_or_target(self):
        banks = copy.deepcopy(self.banks)
        for config in banks["ecommerce"]["status_guard"].values():
            for view in ("known", "unknown"):
                config[view] = ["Nè, " + text for text in config[view]]
        before = self.row("ecommerce", "request_return", "delivered", False)
        after = self.row("ecommerce", "request_return", "delivered", False, banks)
        self.assertNotEqual(before["audio_text"], after["audio_text"])
        for key in ("environment", "label", "state_hash_final"):
            self.assertEqual(before[key], after[key])
        spoken = {
            "wrong_item": "giao sai hàng",
            "damaged": "hàng bị vỡ",
            "changed_mind": "mình đổi ý",
            "other": "lý do khác",
        }
        self.assertIn(
            spoken[after["label"]["tool_calls"][-1]["arguments"]["reason"]],
            after["audio_text"],
        )


if __name__ == "__main__":
    unittest.main()

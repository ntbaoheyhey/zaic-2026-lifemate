"""Session status, historical observations and unrequested records remain sound."""

import copy
import importlib
import unittest
from pathlib import Path


class SessionClosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(__file__).resolve().parents[1] / "work/c-synth/c46-banks"
        if not directory.exists():
            raise unittest.SkipTest("C session closure wording banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(directory)
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_session_closure")
        cls.generator = importlib.import_module("c_generate_synth")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, mode, seed=5600000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "parking",
            "syn-c-c99-004600", seed, self.templates, mode=mode,
        )

    def test_history_changes_required_calls_without_changing_final_effect(self):
        for seed in range(5600000, 5600020):
            rows = [self.row(mode, seed) for mode in ("lookup", "known", "completed")]
            self.assertEqual(len({row["state_hash_final"] for row in rows}), 1)
            for row, count in zip(rows, (2, 1, 0), strict=True):
                self.assertEqual(len(row["label"]["tool_calls"]), count)
                before_row = copy.deepcopy(row)
                env, before, _ = self.runtime.replay(row)
                self.assertEqual(row, before_row)
                final = env.get_state()["parking"]
                target = row["meta"]["session_closure"]["target_id"]
                for old in row["environment"]["parking"]["sessions"]:
                    actual = next(s for s in final["sessions"] if s["id"] == old["id"])
                    self.assertEqual(actual, {**old, "status": "ended"} if old["id"] == target else old)
                if count == 0:
                    self.assertEqual(env.get_state(), before)
                elif count == 1:
                    self.assertEqual(row["label"]["tool_calls"][0]["name"], "parking.end_session")
                for data, form in ((row, "teammate"), (self.runtime.render(row), "trainer")):
                    result = self.validator.worker((data, form))
                    self.assertTrue(result["pass"], result)

    def test_noise_cannot_change_item_scope_or_serving_nouns(self):
        row = self.row("known")
        row["audio_text"] = "Tra từng loại trong bếp và xem khẩu phần của công thức nhé."
        for before, after in (("loại", "bài"), ("khẩu phần", "khẩu bên"), ("bếp", "với")):
            patterns = {"patterns": [{"from": before, "to": after, "weight": 1, "type": "substitution"}]}
            self.assertFalse(self.generator.safe_noise(copy.deepcopy(row), patterns, 5600046))

    def test_historical_read_snapshot_stays_active_after_closure(self):
        for mode in ("known", "completed"):
            row = self.row(mode)
            target = row["meta"]["session_closure"]["target_id"]
            observed = row["history"][1]["tool_results"][0]["sessions"]
            self.assertEqual(next(s for s in observed if s["id"] == target)["status"], "reserved")
            if mode == "completed":
                self.assertEqual(row["history"][1]["tool_results"][1]["session"]["status"], "ended")
                corrupted = copy.deepcopy(row)
                corrupted["history"][1]["tool_results"][1]["session"]["status"] = "reserved"
                self.assertFalse(self.validator.worker((corrupted, "teammate"))["pass"])

    def test_wording_does_not_choose_calls_and_logic_noise_is_locked(self):
        altered = copy.deepcopy(self.banks)
        for mode in ("lookup", "known", "completed"):
            altered["parking"]["session_closure"][mode] = [
                "Ờ nhé, " + p for p in altered["parking"]["session_closure"][mode]
            ]
            a, b = self.row(mode), self.row(mode, banks=altered)
            self.assertNotEqual(a["audio_text"], b["audio_text"])
            for key in ("environment", "label", "state_hash_final"):
                self.assertEqual(a[key], b[key])
            self.assertEqual(
                [t for t in a["history"] if t["role"] == "assistant"],
                [t for t in b["history"] if t["role"] == "assistant"],
            )
            patterns = {"patterns": [{"from": "kết thúc", "to": "", "weight": 1, "type": "deletion"}]}
            self.assertFalse(self.generator.safe_noise(a, patterns, 5600000))


if __name__ == "__main__":
    unittest.main()

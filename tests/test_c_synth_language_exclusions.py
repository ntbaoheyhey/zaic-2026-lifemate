"""Language constraints must not become unestablished future action triggers."""

import copy
import importlib
import unittest
from pathlib import Path


class LanguageExclusionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "work/c-synth/c39-banks"
        if not path.exists():
            raise unittest.SkipTest("Optional C language-exclusion banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(path)
        cls.generator = importlib.import_module("c_generate_synth")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, banks, seed=4900000):
        return self.scenarios.make_row(
            self.runtime.CATALOG, banks, "translator", "conditions",
            "syn-c-c99-000800", seed, self.templates,
        )

    def test_direct_request_bypasses_future_trigger_wrapper(self):
        for phrase in self.banks["translator"]["language_exclusions"]:
            banks = copy.deepcopy(self.banks)
            banks["translator"]["families"]["conditions"] = [
                "WAIT_FOR_FUTURE_TRIGGER {request}"
            ]
            banks["translator"]["language_exclusions"] = [phrase]
            row = self.row(banks)
            self.assertNotIn("WAIT_FOR_FUTURE_TRIGGER", row["audio_text"])
            self.assertIn("tiếng Anh", row["audio_text"])
            self.assertIn("tiếng pháp", row["audio_text"].casefold())
            calls = row["label"]["tool_calls"]
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0]["arguments"]["to_lang"], "en")
            self.assertIn(calls[0]["arguments"]["text"], row["audio_text"])
            env, before, _ = self.runtime.replay(row)
            self.assertEqual(env.get_state(), before)
            self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
            self.assertTrue(self.validator.worker((self.runtime.render(row), "trainer"))["pass"])

    def test_wording_does_not_select_language_or_content(self):
        banks = copy.deepcopy(self.banks)
        banks["translator"]["language_exclusions"] = [
            "Bạn ơi, " + s for s in banks["translator"]["language_exclusions"]
        ]
        for seed in range(4900000, 4900020):
            first, second = self.row(self.banks, seed), self.row(banks, seed)
            self.assertNotEqual(first["audio_text"], second["audio_text"])
            for key in ("label", "environment", "state_hash_final"):
                self.assertEqual(first[key], second[key])

    def test_noise_keeps_language_exclusion(self):
        patterns = {"patterns": [
            {"from": word, "to": "", "weight": 1, "type": "deletion"}
            for word in ("Anh", "Pháp", "không", "đừng", "hổng", "chỉ")
        ]}
        row = self.row(self.banks)
        self.assertFalse(self.generator.safe_noise(row, patterns, 4900000))
        self.assertNotIn("audio_text_asr", row)

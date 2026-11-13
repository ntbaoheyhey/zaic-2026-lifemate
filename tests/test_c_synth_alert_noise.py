"""Action and notification intent survive the W-PM noisy-view transformation."""

import importlib
import unittest
from pathlib import Path


class AlertNoiseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        if not (root / "outputs/handoff/v22/synth/pack-v1/synthlib.py").exists():
            raise unittest.SkipTest("Optional C pack absent")
        cls.generator = importlib.import_module("c_generate_synth")

    def test_alert_and_notification_verbs_cannot_be_replaced_or_deleted(self):
        for verb, replacement in (
            ("báo", "bếp"),
            ("nhắc", ""),
            ("cảnh", "cạnh"),
            ("thông", ""),
        ):
            row = {
                "audio_text": f"{verb} khi mã ZTEST vượt 34000 đồng",
                "label": {
                    "tool_calls": [
                        {
                            "name": "stocks.set_price_alert",
                            "arguments": {
                                "symbol": "ZTEST",
                                "price": 34000,
                                "direction": "above",
                            },
                        }
                    ]
                },
                "meta": {},
                "environment": {},
            }
            confusions = {
                "patterns": [
                    {
                        "from": verb,
                        "to": replacement,
                        "weight": 1,
                        "type": "substitution" if replacement else "deletion",
                    }
                ]
            }
            self.assertFalse(self.generator.safe_noise(row, confusions, 2702184))
            self.assertNotIn("audio_text_asr", row)

    def test_recipe_save_phrase_survives_observed_syllable_confusions(self):
        for original, replacement in (("lại", "tiền"), ("công", "con"), ("thức", "")):
            with self.subTest(original=original):
                row = {
                    "audio_text": "Mình muốn giữ lại công thức súp đậu nha.",
                    "label": {
                        "tool_calls": [
                            {
                                "name": "recipes.save",
                                "arguments": {"recipe_id": "recipe-test"},
                            }
                        ]
                    },
                    "meta": {},
                    "environment": {},
                }
                confusions = {
                    "patterns": [
                        {
                            "from": original,
                            "to": replacement,
                            "weight": 1,
                            "type": "substitution" if replacement else "deletion",
                        }
                    ]
                }
                self.assertFalse(self.generator.safe_noise(row, confusions, 3000500))
                self.assertNotIn("audio_text_asr", row)

    def test_transit_noise_never_changes_riding_into_parking(self):
        row = {
            "audio_text": "Mình muốn thẻ đi xe có thêm 50000 đồng nữa, bạn nạp hộ mình.",
            "label": {
                "tool_calls": [
                    {
                        "name": "public_transit.topup_card",
                        "arguments": {"amount": 50000},
                    }
                ]
            },
            "meta": {"app": "public_transit"},
            "environment": {},
        }
        confusions = {
            "patterns": [
                {"from": "đi", "to": "để", "weight": 1, "type": "substitution"}
            ]
        }
        self.assertFalse(self.generator.safe_noise(row, confusions, 3200000))
        self.assertNotIn("audio_text_asr", row)

    def test_exclusion_existence_and_boolean_links_survive_noise(self):
        for original, replacement in (
            ("phải", "thay"),
            ("có", "coi"),
            ("và", "hoặc"),
            ("hoặc", "và"),
            ("mà", "rứa"),
            ("khi", ""),
        ):
            with self.subTest(original=original, replacement=replacement):
                row = {
                    "audio_text": f"Mình chỉ chọn điều kiện {original} phù hợp nha.",
                    "label": {"tool_calls": []},
                    "meta": {"family": "conditions"},
                    "environment": {},
                }
                patterns = {
                    "patterns": [{"from": original, "to": replacement,
                                  "weight": 1, "type": "substitution"}]
                }
                self.assertFalse(self.generator.safe_noise(row, patterns, 3604167))
                self.assertNotIn("audio_text_asr", row)

    def test_noise_cannot_introduce_recipient_or_message_action(self):
        for original, replacement in (
            ("giúp", "chị"),
            ("dùm", "em"),
            ("nhớ", "nhắn"),
            ("bạn", "bàn"),
        ):
            with self.subTest(original=original, replacement=replacement):
                row = {
                    "audio_text": f"{original} mình làm nhé.",
                    "label": {"tool_calls": []},
                    "meta": {},
                    "environment": {},
                }
                confusions = {
                    "patterns": [
                        {"from": original, "to": replacement,
                         "weight": 1, "type": "substitution"},
                        {"from": "nhé", "to": "nha",
                         "weight": 1, "type": "substitution"},
                    ]
                }
                self.assertTrue(self.generator.safe_noise(row, confusions, 3900000))
                self.assertEqual(row["audio_text_asr"], row["audio_text"].replace("nhé", "nha"))

    def test_conditional_speaker_and_serving_unit_survive_observed_noise(self):
        for original, replacement in (
            ("mình", "hùng"),
            ("tôi", "thôi"),
            ("tui", ""),
            ("tớ", "nó"),
            ("nói", "nồi"),
            ("chứ", ""),
            ("người", "mưa"),
        ):
            with self.subTest(original=original, replacement=replacement):
                row = {
                    "audio_text": f"Nếu {original} đúng thì làm giùm nhé.",
                    "label": {"tool_calls": []},
                    "meta": {"family": "conditions"},
                    "environment": {},
                }
                patterns = {
                    "patterns": [
                        {"from": original, "to": replacement,
                         "weight": 1, "type": "substitution"},
                        {"from": "nhé", "to": "nha",
                         "weight": 1, "type": "substitution"},
                    ]
                }
                self.assertTrue(self.generator.safe_noise(row, patterns, 3800000))
                self.assertIn(original, row["audio_text_asr"])
                self.assertEqual(row["audio_text_asr"], row["audio_text"].replace("nhé", "nha"))


if __name__ == "__main__":
    unittest.main()

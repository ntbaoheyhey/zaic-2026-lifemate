import copy
import unittest

from v21_noise import CURRENT_PREFIX, augment, paired_rows


class NoiseTests(unittest.TestCase):
    def fixture(self):
        raw = {
            "id": "train_1",
            "audio": "current.wav",
            "audio_text": "Gửi Lan hai vé",
            "context": {},
            "history": [
                {"role": "user", "audio": "history.wav", "audio_text": "Tìm Lan"}
            ],
        }
        source = {
            "id": "train_1",
            "parent_id": "train_1",
            "kind": "gold",
            "function_masked": False,
            "first_current_message": 5,
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "send",
                        "parameters": {
                            "type": "object",
                            "required": ["name", "count"],
                            "properties": {
                                "name": {"type": "string"},
                                "count": {"type": "integer"},
                            },
                        },
                    },
                }
            ],
            "messages": [
                {"role": "system", "content": "rules"},
                {"role": "user", "content": "Tìm Lan"},
                {"role": "assistant", "content": ""},
                {"role": "tool", "content": '{"name":"Lan"}'},
                {"role": "user", "content": CURRENT_PREFIX + raw["audio_text"]},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "send",
                                "arguments": {"name": "Lan", "count": 2},
                            }
                        }
                    ],
                },
                {"role": "tool", "content": '{"count":2}'},
            ],
        }
        return source, raw

    def test_name_errors_remain_and_every_user_turn_is_replaced(self):
        source, raw = self.fixture()
        original = copy.deepcopy(source)
        noisy, decision = augment(
            source, raw, {"current.wav": "gửi lam 2 vé", "history.wav": "tìm nam"}
        )
        self.assertEqual(decision["reason"], "kept")
        self.assertEqual(noisy["messages"][1]["content"], "tìm nam")
        self.assertEqual(
            noisy["messages"][4]["content"], CURRENT_PREFIX + "gửi lam 2 vé"
        )
        self.assertEqual(noisy["messages"][5:], source["messages"][5:])
        self.assertEqual(source, original)

    def test_missing_number_cannot_be_rescued_by_its_future_result(self):
        source, raw = self.fixture()
        transcripts = {"current.wav": "gửi lam vé", "history.wav": "tìm nam"}
        noisy, decision = augment(source, raw, transcripts)
        self.assertIsNone(noisy)
        self.assertEqual(decision["reason"], "unrecoverable-required-number")
        source["messages"][3]["content"] = '{"count":2,"name":"Lan"}'
        self.assertIsNotNone(augment(source, raw, transcripts)[0])

    def test_missing_transcripts_fail_and_empty_transcripts_are_excluded(self):
        source, raw = self.fixture()
        with self.assertRaisesRegex(ValueError, "Missing transcript"):
            augment(source, raw, {})
        self.assertIsNone(
            augment(source, raw, {"current.wav": "", "history.wav": "x"})[0]
        )

    def test_exact_half_mix_and_exclusion_coverage(self):
        source, raw = self.fixture()
        rows, _ = paired_rows(
            [source],
            {raw["id"]: raw},
            {"current.wav": "gửi lam 2 vé", "history.wav": "x"},
            [],
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["kind"], "gold")
        self.assertEqual(rows[1]["kind"], "zipformer")
        with self.assertRaisesRegex(ValueError, "coverage"):
            paired_rows([source], {raw["id"]: raw}, {}, [raw["id"]])

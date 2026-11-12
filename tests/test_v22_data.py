import copy
import unittest

from v21_noise import CURRENT_PREFIX
from v22_data import noisy_view, validate_sources


class V22DataTests(unittest.TestCase):
    def test_noise_preserves_targets_even_when_a_number_is_lost(self):
        source = {
            "id": "train_1",
            "parent_id": "train_1",
            "kind": "gold",
            "tools": [{"function": {"name": "bank.transfer"}}],
            "messages": [
                {"role": "user", "content": "previous speech"},
                {"role": "assistant", "content": "history reply"},
                {"role": "user", "content": CURRENT_PREFIX + "transfer 123"},
                {"role": "assistant", "tool_calls": [{"amount": 123}]},
                {"role": "tool", "content": "observation"},
            ],
        }
        raw = {
            "id": "train_1",
            "audio": "last.wav",
            "audio_text": "transfer 123",
            "history": [
                {"role": "user", "audio": "first.wav", "audio_text": "previous speech"}
            ],
        }
        before = copy.deepcopy(source)
        result = noisy_view(
            source, raw, {"last.wav": "garbled request", "first.wav": "noise"}, "asr"
        )
        self.assertEqual(source, before)
        self.assertEqual(result["messages"][0]["content"], "noise")
        self.assertEqual(
            result["messages"][2]["content"], CURRENT_PREFIX + "garbled request"
        )
        self.assertEqual(
            [m for m in result["messages"] if m["role"] != "user"],
            [m for m in source["messages"] if m["role"] != "user"],
        )
        self.assertIsNone(
            noisy_view(source, raw, {"last.wav": "", "first.wav": "noise"}, "asr")
        )
        with self.assertRaises(KeyError):
            noisy_view(source, raw, {"last.wav": "noise"}, "asr")

    def test_final_arms_may_use_dev_but_never_test_ancestry(self):
        rows = [{"id": "b6-train_1", "parent_id": "train_1"}]
        with self.assertRaises(ValueError):
            validate_sources(rows, ["train_1"])
        validate_sources(rows, ["train_1"], final_all_data=True)
        for row in [
            {"id": "public_test_1"},
            {"id": "copy", "ancestor_ids": ["private_test_1"]},
            {"id": "copy", "split": "public_test"},
        ]:
            with self.assertRaises(ValueError):
                validate_sources([row], [], final_all_data=True)
        validate_sources([{"id": "u2pilot-1-grocery", "runtime_panel": "public"}], [])

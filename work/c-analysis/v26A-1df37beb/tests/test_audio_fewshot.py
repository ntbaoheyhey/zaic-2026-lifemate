import copy
import unittest

from prepare_audio_fewshot import replace_speech


class AudioFewshotTests(unittest.TestCase):
    def fixture(self):
        row = {
            "id": "train-example",
            "context": {"installed_apps": {}},
            "audio": "audio/current.wav",
            "audio_text": "gold current",
            "history": [
                {"role": "user", "audio": "audio/past.wav", "audio_text": "gold past"}
            ],
        }
        example = {
            "id": "train-example",
            "reference_tokens": 42,
            "messages": [
                {"role": "user", "content": "example context"},
                {"role": "user", "content": "gold past"},
                {"role": "assistant", "content": "historical observation"},
                {
                    "role": "user",
                    "content": "YÊU CẦU CUỐI CẦN THỰC HIỆN:\ngold current",
                },
                {"role": "tool", "content": "actual result"},
            ],
        }
        return (
            row,
            example,
            {
                "audio/current.wav": "recognized current",
                "audio/past.wav": "recognized past",
            },
        )

    def test_changes_only_speech_preserves_context_actions_rank_and_source(self):
        row, example, transcripts = self.fixture()
        before = copy.deepcopy(example)
        result = replace_speech(example, row, transcripts, {"train-example"})
        self.assertEqual(example, before)
        self.assertEqual(result["reference_tokens"], 42)
        self.assertEqual(result["messages"][0], example["messages"][0])
        self.assertEqual(result["messages"][2], example["messages"][2])
        self.assertEqual(result["messages"][-1], example["messages"][-1])
        self.assertEqual(result["messages"][1]["content"], "recognized past")
        self.assertEqual(
            result["messages"][3]["content"],
            "YÊU CẦU CUỐI CẦN THỰC HIỆN:\nrecognized current",
        )

    def test_rejects_missing_asr_heldout_and_mismatched_source(self):
        row, example, transcripts = self.fixture()
        for allowed, mapping in [
            ({"another-id"}, transcripts),
            ({"train-example"}, {}),
            ({"train-example"}, {**transcripts, "audio/current.wav": ""}),
        ]:
            with self.assertRaises(ValueError):
                replace_speech(example, row, mapping, allowed)
        row["audio_text"] = "different source"
        with self.assertRaises(ValueError):
            replace_speech(example, row, transcripts, {"train-example"})

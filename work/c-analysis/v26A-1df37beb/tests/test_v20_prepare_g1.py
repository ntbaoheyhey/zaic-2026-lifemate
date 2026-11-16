import copy
import unittest

from v20_prepare_g1 import clean_ids, mask_trajectories


class V20PrepareG1Tests(unittest.TestCase):
    def test_duplicate_transcript_ancestry_is_heldout(self):
        raw = {
            "h": {"audio_text": "Café"},
            "duplicate": {"audio_text": " CAFE\u0301 "},
            "clean": {"audio_text": "Khác"},
        }
        kept, excluded = clean_ids(raw, {"h"})
        self.assertEqual(kept, ["clean"])
        self.assertEqual(excluded, ["duplicate", "h"])

    def test_mask_changes_full_trajectory_and_keeps_values(self):
        call = {"name": "notes.create", "arguments": {"content": "Giữ nguyên"}}
        row = {
            "id": "one",
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "notes.create",
                        "description": "Create a note",
                        "parameters": {
                            "type": "object",
                            "properties": {"content": {"type": "string"}},
                            "required": ["content"],
                        },
                    },
                }
            ],
            "messages": [
                {"role": "user", "content": "Ghi chú"},
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [{"type": "function", "id": "a", "function": call}],
                },
                {"role": "tool", "name": "notes.create", "content": '{"ok":true}'},
                {"role": "assistant", "content": ""},
            ],
        }
        rows = [{**copy.deepcopy(row), "id": str(i)} for i in range(10)]
        self.assertEqual(mask_trajectories(rows), 3)
        for changed in rows:
            action = changed["messages"][1]["tool_calls"][0]["function"]
            if changed["function_masked"]:
                self.assertNotEqual(action["name"], call["name"])
                self.assertEqual(list(action["arguments"].values()), ["Giữ nguyên"])
                self.assertEqual(changed["messages"][2]["name"], action["name"])
                self.assertEqual(
                    changed["tools"][0]["function"]["name"], action["name"]
                )
            else:
                self.assertEqual(action, call)


if __name__ == "__main__":
    unittest.main()

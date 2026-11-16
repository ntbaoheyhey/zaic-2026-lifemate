import copy
import json
import unittest

from v26_g1_provenance import check_observations, transform_gold


class ReplayProvenanceTest(unittest.TestCase):
    def fixture(self):
        action = {"name": "fixture.read", "arguments": {"query": "sample"}}
        result = {"ok": True, "items": [{"id": "chosen"}]}
        row = {
            "first_current_message": 0,
            "messages": [
                {"role": "assistant", "tool_calls": [{"id": "c0", "function": action}]},
                {
                    "role": "tool",
                    "name": action["name"],
                    "tool_call_id": "c0",
                    "content": json.dumps(result),
                },
            ],
        }

        class Env:
            def validate(self, *_):
                return {"ok": True}

            def call(self, *_):
                return copy.deepcopy(result)

            def get_tool_calls(self):
                return [action]

            def get_state_hash(self):
                return "complete-state"

        return row, Env(), action

    def test_changed_observation_is_rejected_even_when_final_state_matches(self):
        row, env, action = self.fixture()
        check_observations(row, env, [action], "complete-state")
        row["messages"][1]["content"] = '{"ok":true,"items":[]}'
        with self.assertRaisesRegex(ValueError, "observation differs"):
            check_observations(row, env, [action], "complete-state")

    def test_final_state_and_target_changes_are_rejected(self):
        row, env, action = self.fixture()
        with self.assertRaisesRegex(ValueError, "final state"):
            check_observations(row, env, [action], "different-state")
        with self.assertRaisesRegex(ValueError, "targets differ"):
            check_observations(row, env, [], "complete-state")

    def test_b1_reconstructs_both_source_gold_and_initial_state(self):
        original = {
            "audio_text": "Set old phrase",
            "label": {
                "tool_calls": [
                    {"name": "fixture.write", "arguments": {"content": "old phrase"}}
                ],
                "final_state": {"note": "old phrase"},
            },
        }
        target = {
            "kind": "B1",
            "first_current_message": 0,
            "messages": [
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "fixture.write",
                                "arguments": {"content": "new phrase"},
                            }
                        }
                    ],
                }
            ],
        }
        changed, initial = transform_gold(original, {"note": "old phrase"}, target, {})
        self.assertEqual(changed["audio_text"], "Set new phrase")
        self.assertEqual(changed["label"]["final_state"], initial)
        self.assertEqual(original["audio_text"], "Set old phrase")

    def test_one_replacement_can_change_a_title_and_its_longer_content(self):
        original = {
            "label": {
                "tool_calls": [
                    {
                        "name": "fixture.write",
                        "arguments": {
                            "title": "old phrase",
                            "content": "old phrase is the subject",
                        },
                    }
                ]
            }
        }
        target = {
            "kind": "B1",
            "first_current_message": 0,
            "messages": [
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "fixture.write",
                                "arguments": {
                                    "title": "new phrase",
                                    "content": "new phrase is the subject",
                                },
                            }
                        }
                    ],
                }
            ],
        }
        changed, _ = transform_gold(original, {}, target, {})
        self.assertEqual(
            changed["label"]["tool_calls"][0]["arguments"],
            {"title": "new phrase", "content": "new phrase is the subject"},
        )


if __name__ == "__main__":
    unittest.main()

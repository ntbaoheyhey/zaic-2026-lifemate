"""Reject changes that could silently alter supervised training or tool schemas."""

import copy
import json
import unittest

from card_pool_review import canonical_sha, expected_tools, targets, verify_pair


class CardPoolReviewTests(unittest.TestCase):
    def setUp(self):
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "sample.inspect",
                    "description": "Read one item",
                    "parameters": {
                        "type": "object",
                        "properties": {"key": {"type": "string"}},
                    },
                },
            }
        ]
        self.cards = [
            {
                "tool": "sample.inspect",
                "schema_sha256": canonical_sha(self.tools[0]["function"]["parameters"]),
                "text": "Returns the selected item",
                "params": {"key": "Existing item key"},
            }
        ]
        self.parent = {
            "id": "invented-one",
            "parent_id": "invented-one",
            "input_ids": [1, 2],
            "labels": [-100, 2],
            "spans": [{"message_index": 1, "start": 1, "end": 2}],
        }
        self.child = copy.deepcopy(self.parent)
        self.child.update(input_ids=[1, 3, 2], labels=[-100, -100, 2])
        self.child["spans"] = [{"message_index": 1, "start": 2, "end": 3}]
        self.report = {"dropout_seed": 2026, "dropout": 0}

    @staticmethod
    def render(tools, request="inspect the selected item"):
        return (
            "header\n<tools>\n"
            + "\n".join(map(json.dumps, tools))
            + "\n</tools>\n"
            + request
        )

    def verify(self, child=None, tools=None, request="inspect the selected item"):
        merged = expected_tools(self.tools, self.cards, "SYNTH:invented-one", 2026, 0)
        verify_pair(
            self.parent,
            self.child if child is None else child,
            self.render(self.tools),
            self.render(merged if tools is None else tools, request),
            self.cards,
            "SYNTH",
            self.report,
        )

    def test_documentation_only_passes(self):
        self.verify()

    def test_changed_request_fails(self):
        with self.assertRaisesRegex(ValueError, "outside tool"):
            self.verify(request="perform a different operation")

    def test_changed_schema_fails(self):
        changed = expected_tools(self.tools, self.cards, "SYNTH:invented-one", 2026, 0)
        changed[0]["function"]["parameters"]["properties"]["key"]["type"] = "integer"
        with self.assertRaisesRegex(ValueError, "Unexpected schema"):
            self.verify(tools=changed)

    def test_changed_supervision_fails(self):
        changed = copy.deepcopy(self.child)
        changed["labels"][0] = 1
        with self.assertRaisesRegex(ValueError, "Supervised target"):
            self.verify(child=changed)

    def test_corrupt_mask_fails(self):
        with self.assertRaisesRegex(ValueError, "Loss-mask length"):
            targets({"input_ids": [1], "labels": []})
        with self.assertRaisesRegex(ValueError, "Label differs"):
            targets({"input_ids": [1], "labels": [2]})

    def test_same_target_at_wrong_position_fails(self):
        changed = copy.deepcopy(self.child)
        changed.update(input_ids=[1, 2, 3], labels=[-100, 2, -100])
        with self.assertRaisesRegex(ValueError, "token positions"):
            self.verify(child=changed)

    def test_changed_ancestry_fails(self):
        changed = copy.deepcopy(self.child)
        changed["parent_id"] = "another-source"
        with self.assertRaisesRegex(ValueError, "Source metadata"):
            self.verify(child=changed)

    def test_dropout_and_schema_mismatch_preserve_original(self):
        self.assertEqual(
            expected_tools(self.tools, self.cards, "row", 2026, 1), self.tools
        )
        cards = copy.deepcopy(self.cards)
        cards[0]["schema_sha256"] = "0" * 64
        self.assertEqual(expected_tools(self.tools, cards, "row", 2026, 0), self.tools)


if __name__ == "__main__":
    unittest.main()

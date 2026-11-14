import copy
import json
import unittest
from pathlib import Path

from v20_train_core import render_trajectory
from v23_synth_intake import call_only_render
from v25_card_training import render_row, supervised_tokens

from lifemate.tool_cards import schema_sha256


class CardTrainingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from transformers import AutoTokenizer
        except ImportError:
            raise unittest.SkipTest("Native tokenizer is unavailable") from None
        path = Path(__file__).resolve().parents[1] / "data/tool_cards/tokenizer-native"
        if not path.exists():
            raise unittest.SkipTest("Pinned native tokenizer is unavailable")
        cls.tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)

    def fixture(self, synthetic=False):
        schema = {"type": "object", "properties": {}, "required": []}
        row = {
            "id": "invented-training-fixture",
            "parent_id": "invented-training-fixture",
            "kind": "program",
            "function_masked": False,
            "messages": [
                {"role": "system", "content": "Program-invented fixture."},
                {"role": "user", "content": "Earlier request."},
                {"role": "assistant", "content": "Earlier explanatory prose."},
                {"role": "user", "content": "Read the item."},
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "type": "function",
                            "function": {"name": "invented.read", "arguments": {}},
                        }
                    ],
                },
            ],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "invented.read",
                        "description": "Read.",
                        "parameters": schema,
                    },
                }
            ],
        }
        card = {
            "tool": "invented.read",
            "schema_sha256": schema_sha256(schema),
            "text": "Only read the requested item.",
            "params": {},
            "sources": ["invented"],
        }
        rendered = (
            call_only_render(row, self.tokenizer, 16384)
            if synthetic
            else render_trajectory(row["messages"], row["tools"], self.tokenizer)
        )
        reference = {"id": row["id"], "parent_id": row["parent_id"], **rendered}
        return row, reference, [card]

    def test_changed_descriptions_preserve_targets_and_parent_metadata(self):
        row, original, cards = self.fixture()
        changed, text = render_row(
            row, original, self.tokenizer, cards, "GOLD_ALL", dropout=0
        )
        self.assertNotEqual(changed["input_ids"], original["input_ids"])
        self.assertEqual(supervised_tokens(changed), supervised_tokens(original))
        self.assertEqual(changed["parent_id"], original["parent_id"])
        self.assertIn("Only read", text)
        self.assertNotIn("Only read", str(row["tools"]))

    def test_synthetic_historical_prose_stays_masked(self):
        row, original, cards = self.fixture(synthetic=True)
        changed, _ = render_row(
            row, original, self.tokenizer, cards, "SYNTH", dropout=0
        )
        self.assertEqual(changed["masked_history_message_indices"], [2])
        self.assertEqual([s["message_index"] for s in changed["spans"]], [4])
        self.assertEqual(supervised_tokens(changed), supervised_tokens(original))

    def test_sorted_message_pack_preserves_original_call_and_schema_order(self):
        row, _, cards = self.fixture(synthetic=True)
        row["messages"][-1]["tool_calls"][0]["function"]["arguments"] = {
            "zebra": 2,
            "alpha": 1,
        }
        reference = {"id": row["id"], **call_only_render(row, self.tokenizer, 16384)}
        sorted_row = json.loads(json.dumps(row, sort_keys=True))
        changed, _ = render_row(
            sorted_row, reference, self.tokenizer, cards, "SYNTH", dropout=1
        )
        for key in ("input_ids", "labels", "spans"):
            self.assertEqual(changed[key], reference[key])
        changed, _ = render_row(
            sorted_row, reference, self.tokenizer, cards, "SYNTH", dropout=0
        )
        self.assertEqual(supervised_tokens(changed), supervised_tokens(reference))

    def test_full_dropout_preserves_the_parent_bytes(self):
        row, original, cards = self.fixture()
        changed, _ = render_row(
            row, original, self.tokenizer, cards, "GOLD_ALL", dropout=1
        )
        for key in ("input_ids", "labels", "spans"):
            self.assertEqual(changed[key], original[key])

    def test_changed_target_or_test_ancestry_is_rejected(self):
        row, original, cards = self.fixture()
        altered = copy.deepcopy(row)
        altered["messages"][-1]["tool_calls"][0]["function"]["name"] = "invented.write"
        with self.assertRaisesRegex(ValueError, "changed an assistant target"):
            render_row(altered, original, self.tokenizer, cards, "GOLD_ALL")
        row["split"] = "private_test"
        with self.assertRaisesRegex(ValueError, "Test data"):
            render_row(row, original, self.tokenizer, cards, "GOLD_ALL")

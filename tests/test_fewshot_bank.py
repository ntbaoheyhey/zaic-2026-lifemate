import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_fewshot_bank import build_examples, demonstration, training_ids


def replay_fixture(source_id):
    return {
        "id": source_id,
        "item": {
            "context": {
                "installed_apps": {"synthetic": {"tools": ["synthetic.write"]}},
                "current_date": "2026-01-01",
            },
            "history": [],
            "request": "Synthetic training request",
        },
        "steps": [
            {
                "action": {"name": "synthetic.write", "arguments": {"value": 3}},
                "result": {"ok": True, "observed": "synthetic"},
            }
        ],
    }


class Tokenizer:
    def apply_chat_template(self, messages, **kwargs):
        return [0] * len(json.dumps(messages))


class FewShotBankTests(unittest.TestCase):
    def test_original_train_membership_is_required_and_loss_heldout_is_excluded(self):
        original = {
            "dataset_sha256": "data",
            "partitions": {"train": ["a", "b"], "dev": ["d"]},
        }
        prepared = {
            "dataset_sha256": "data",
            "partitions": {"train": ["a"], "train-heldout": ["b"]},
            "provenance": {"original_manifest_sha256": "hash"},
        }
        rows = [replay_fixture("a"), replay_fixture("b")]
        allowed = training_ids(original, prepared, "hash", rows)
        examples, counts = build_examples(rows, allowed, Tokenizer(), token_cap=10000)
        self.assertEqual([x["id"] for x in examples], ["a"])
        self.assertEqual(counts["loss_heldout_excluded"], 1)
        bad = copy.deepcopy(prepared)
        bad["partitions"]["train"] = ["d"]
        with self.assertRaises(ValueError):
            training_ids(original, bad, "hash", [replay_fixture("d"), rows[1]])
        with self.assertRaises(ValueError):
            training_ids(original, prepared, "changed", rows)
        with self.assertRaises(ValueError):
            training_ids(original, prepared, "hash", [rows[0], rows[0]])

    def test_demonstration_preserves_observed_calls_without_supervision_envelope(self):
        row = replay_fixture("source-id-not-for-prompt")
        before = copy.deepcopy(row)
        example = demonstration(row)
        self.assertEqual(row, before)
        self.assertNotIn(row["id"], json.dumps(example["messages"]))
        calls = [
            m["tool_calls"][0]["function"]
            for m in example["messages"]
            if m.get("tool_calls")
        ]
        results = [
            json.loads(m["content"]) for m in example["messages"] if m["role"] == "tool"
        ]
        self.assertEqual(calls, [row["steps"][0]["action"]])
        self.assertEqual(results, [row["steps"][0]["result"]])
        row["item"]["final_state"] = {"private": True}
        with self.assertRaises(ValueError):
            demonstration(row)

    def test_overlong_examples_are_dropped_whole_not_truncated(self):
        rows = [replay_fixture("a")]
        examples, counts = build_examples(rows, {"a"}, Tokenizer(), token_cap=1)
        self.assertEqual(examples, [])
        self.assertEqual(counts["too_long_no_truncation"], 1)

    def test_tokenizer_mapping_counts_input_tokens_not_mapping_fields(self):
        class MappingTokenizer:
            def apply_chat_template(self, messages, **kwargs):
                return {"input_ids": [0] * 100, "attention_mask": [1] * 100}

        examples, counts = build_examples(
            [replay_fixture("a")], {"a"}, MappingTokenizer(), token_cap=10
        )
        self.assertEqual(examples, [])
        self.assertEqual(counts["too_long_no_truncation"], 1)


if __name__ == "__main__":
    unittest.main()

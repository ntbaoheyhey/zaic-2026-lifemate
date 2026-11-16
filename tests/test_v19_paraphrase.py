import json
import unittest

from v19_paraphrase import messages, prepare_requests, task_request, validate_variants


class ParaphraseTests(unittest.TestCase):
    def task(self):
        return {
            "id": "train-one",
            "template_id": "grocery-cart",
            "purpose": "train",
            "visible_input": {
                "request": "Thêm 2 hộp sữa hạnh nhân vào giỏ, chưa đặt hàng."
            },
            "reference_calls": [
                {"name": "grocery.search", "arguments": {"query": "sữa hạnh nhân"}},
                {
                    "name": "grocery.add_to_cart",
                    "arguments": {"product_id": "private-id", "quantity": 2},
                },
            ],
        }

    def test_slots_and_numbers_are_preserved(self):
        row = task_request(self.task())
        good = "Cho vào giỏ 2 hộp sữa hạnh nhân giúp tôi, chưa đặt hàng nhé."
        bad = "Cho vào giỏ 3 hộp sữa hạnh nhân, chưa đặt hàng."
        kept, rejected = validate_variants(row, json.dumps([good, bad]))
        self.assertEqual(kept, [good])
        self.assertTrue(rejected)
        altered = "Cho vào giỏ 2 hộp sữa hạt, chưa đặt hàng."
        self.assertFalse(validate_variants(row, json.dumps([altered, bad]))[0])
        self.assertFalse(
            validate_variants(row, json.dumps([good + " Giao lúc 9.", bad]))[0]
        )

    def test_named_entity_remains_locked_for_immediate_ask(self):
        task = self.task()
        task["initial_state"] = {
            "products": [{"name": "sữa hạnh nhân", "id": "hidden-id"}]
        }
        task["reference_calls"] = [
            {
                "name": "sys.ask_missing_info",
                "arguments": {
                    "tool_name": "grocery.add_to_cart",
                    "params": ["quantity"],
                },
            }
        ]
        row = task_request(task)
        self.assertIn("sữa hạnh nhân", row["locked_values"])
        self.assertNotIn("hidden-id", row["locked_values"])

    def test_teacher_never_sees_reference_calls_or_hidden_ids(self):
        row = task_request(self.task())
        prompt = json.dumps(messages(row), ensure_ascii=False)
        for forbidden in (
            "private-id",
            "grocery.search",
            "reference_calls",
            "initial_state",
        ):
            self.assertNotIn(forbidden, prompt)

    def test_excludes_whole_composite_and_malformed_responses(self):
        task = self.task()
        extra = {**task, "id": "excluded", "template_id": "grocery-cart+held"}
        rows, excluded = prepare_requests(
            [task, extra],
            {"train_families": ["grocery-cart"], "heldout_families": ["held"]},
        )
        self.assertEqual(excluded, ["excluded"])
        for response in ("[]", "{}", "garbage", "[null, 3]"):
            self.assertFalse(validate_variants(rows[0], response)[0])


if __name__ == "__main__":
    unittest.main()

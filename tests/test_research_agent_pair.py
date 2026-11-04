import copy
import unittest

from research_agent_pair import validate_rows
from score_research_agent_pair import empty_breakdown


class ResearchAgentInputTests(unittest.TestCase):
    def setUp(self):
        self.ids = [f"train-{i}" for i in range(150)]
        self.rows = [
            {
                "id": sid,
                "audio": "input.wav",
                "audio_text": "Một yêu cầu train",
                "context": {},
                "history": [],
            }
            for sid in self.ids
        ]

    def test_rejects_missing_duplicate_or_reordered_inputs(self):
        validate_rows(self.rows, self.ids)
        for rows in (self.rows[:-1], list(reversed(self.rows)), [self.rows[0]] * 150):
            with self.assertRaises(ValueError):
                validate_rows(rows, self.ids)

    def test_supervision_never_enters_input(self):
        for key in ("label", "final_state"):
            for nested in (False, True):
                rows = copy.deepcopy(self.rows)
                target = rows[0]["context"] if nested else rows[0]
                target[key] = {"secret": "label"}
                with self.assertRaises(ValueError):
                    validate_rows(rows, self.ids)

    def test_observed_tool_result_label_is_legitimate(self):
        self.rows[0]["history"] = [{"tool_results": [{"label": "ghi chú"}]}]
        validate_rows(self.rows, self.ids)
        self.rows[0]["history"][0]["tool_results"][0]["final_state"] = {}
        with self.assertRaises(ValueError):
            validate_rows(self.rows, self.ids)

    def test_empty_separates_correct_no_call_and_failures(self):
        detail = {"predicted_calls": 0, "gold_calls": 1}
        result = empty_breakdown(
            [
                detail,
                {**detail, "timed_out": True},
                {**detail, "execution_error": True},
                {**detail, "gold_calls": 0},
                {**detail, "gold_calls": 0, "timed_out": True},
                {**detail, "predicted_calls": 1},
            ]
        )
        self.assertEqual(result["empty"], 5)
        self.assertEqual(result["correct_zero_call"], 1)
        self.assertEqual(result["false_empty"], 3)
        self.assertEqual(result["false_empty_without_timeout"], 1)
        self.assertEqual(result["empty_with_timeout"], 2)
        self.assertEqual(result["empty_with_execution_error"], 1)

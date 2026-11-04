import copy
import unittest

from research_agent_pair import validate_rows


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

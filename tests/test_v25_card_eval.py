import copy
import unittest

from v25_card_eval import validate_visible, visible_rows
from v25_score_cards import verdict


class VisibleEvaluationTests(unittest.TestCase):
    def test_pilot_requires_both_complete_panels_and_exact_thresholds(self):
        panels = {
            "off": {"complete": True, "value": 40.0, "empty": 10},
            "on": {"complete": True, "value": 43.0, "empty": 15},
        }
        self.assertEqual(verdict(panels)["value"], "pass")
        panels["on"]["empty"] = 16
        self.assertEqual(verdict(panels)["value"], "fail")
        panels["on"].update(empty=10, value=42.999)
        self.assertEqual(verdict(panels)["value"], "fail")
        panels["on"]["complete"] = False
        self.assertIsNone(verdict(panels)["value"])

    def row(self):
        return {
            "id": "train_invented",
            "context": {"installed_apps": ["invented"]},
            "history": [{"role": "user", "audio_text": "Earlier request."}],
            "audio_text": "Read the invented item.",
            "label": {"final_state": "must stay local"},
            "final_state": "must stay local",
        }

    def test_gold_and_final_state_are_removed_without_changing_visible_inputs(self):
        row = self.row()
        source = copy.deepcopy(row)
        result = visible_rows([row], [row["id"]])
        self.assertEqual(row, source)
        self.assertEqual(set(result[0]), {"id", "context", "history", "audio_text"})
        self.assertEqual(result[0]["context"], row["context"])
        result[0]["history"].clear()
        self.assertEqual(row, source)

    def test_hidden_history_fields_and_nontrain_or_duplicate_ids_fail_closed(self):
        row = self.row()
        for ids in (["test_invented"], [row["id"], row["id"]]):
            with self.assertRaises(ValueError):
                visible_rows([row], ids)
        row["history"][0]["label"] = {}
        with self.assertRaisesRegex(ValueError, "nonvisible"):
            visible_rows([row], [row["id"]])
        with self.assertRaisesRegex(ValueError, "visible fields"):
            validate_visible([row])

    def test_label_named_tool_parameter_remains_visible(self):
        row = self.row()
        row["history"] = [
            {
                "role": "assistant",
                "tool_calls": [
                    {"name": "invented.set", "arguments": {"label": "example"}}
                ],
            }
        ]
        result = visible_rows([row], [row["id"]])
        self.assertEqual(result[0]["history"], row["history"])

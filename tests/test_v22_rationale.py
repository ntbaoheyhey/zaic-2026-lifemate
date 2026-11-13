import copy
import json
import unittest
from types import SimpleNamespace

from test_v20_train_core import Tokenizer
from v20_train_core import render_trajectory
from v22_rationale import accepted_reason, annotate, requests_for
from v22_rationale_data import selected_rows, source_coverage


class RationaleTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            "id": "train_1",
            "parent_id": "train_1",
            "kind": "gold",
            "tools": [],
            "first_current_message": 3,
            "messages": [
                {"role": "user", "content": "history"},
                {"role": "assistant", "content": "past action"},
                {"role": "user", "content": "current request for account X"},
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"function": {"name": "balance", "arguments": {"account": "X"}}}
                    ],
                },
                {"role": "tool", "content": json.dumps({"balance": 1739})},
                {"role": "assistant", "content": ""},
            ],
        }
        self.tokenizer = SimpleNamespace(encode=lambda text, **kw: text.split())

    def test_requests_separate_current_result_from_prior_observations(self):
        requests = list(requests_for(self.row))
        self.assertEqual([r["message_index"] for r in requests], [3, 5])
        self.assertNotIn("1739", json.dumps(requests[0]["conversation"]))
        self.assertIn("1739", json.dumps(requests[0]["current_call_result"]))
        self.assertIn("1739", json.dumps(requests[1]["conversation"]))
        self.assertEqual(requests[1]["current_call_result"], [])

    def test_filter_rejects_result_leakage_but_allows_it_after_observation(self):
        call, stop = requests_for(self.row)
        self.assertFalse(accepted_reason("Số dư là 1739.", call, self.tokenizer)[0])
        self.assertTrue(
            accepted_reason("Số dư là 1739 nên đã đủ thông tin.", stop, self.tokenizer)[
                0
            ]
        )
        self.assertTrue(
            accepted_reason("Cần đọc số dư tài khoản X.", call, self.tokenizer)[0]
        )
        for text in ("", "word " * 61, '<tool_call>{"name":"balance"}</tool_call>'):
            self.assertFalse(accepted_reason(text, call, self.tokenizer)[0])

    def test_annotation_preserves_actions_and_masks_history_loss(self):
        before = copy.deepcopy(self.row)
        reasons = {r["id"]: "Lý do đã đủ." for r in requests_for(self.row)}
        result = annotate(self.row, reasons)
        self.assertEqual(self.row, before)
        self.assertEqual(result["messages"][:3], before["messages"][:3])
        self.assertEqual(
            result["messages"][3]["tool_calls"], before["messages"][3]["tool_calls"]
        )
        rendered = render_trajectory(
            result["messages"], [], Tokenizer(), supervision="current"
        )
        history = rendered["spans"][0]
        self.assertTrue(
            all(
                n == -100 for n in rendered["labels"][history["start"] : history["end"]]
            )
        )
        targets = "".join(chr(n) for n in rendered["labels"] if n != -100)
        self.assertEqual(targets.count("<think>"), 2)
        self.assertIsNone(annotate(self.row, {}))

    def test_empty_gold_has_one_stop_rationale(self):
        self.row["messages"] = self.row["messages"][:3] + [
            {"role": "assistant", "content": ""}
        ]
        requests = list(requests_for(self.row))
        self.assertEqual(len(requests), 1)
        result = annotate(
            self.row, {requests[0]["id"]: "Không có hành động cần thực hiện."}
        )
        self.assertIn("<think>", result["messages"][-1]["content"])
        self.assertNotIn("tool_calls", result["messages"][-1])

    def test_coverage_requires_every_view_and_every_final_turn_step(self):
        clean = self.row
        noisy = copy.deepcopy(clean)
        noisy["id"] += ":noisy"
        rows = {row["id"]: row for row in (clean, noisy)}
        records = [
            {"id": request["id"], "accepted": True, "text": "Cần kiểm tra tài khoản X."}
            for request in requests_for(clean)
        ]
        selected, report = selected_rows(rows, records, self.tokenizer)
        self.assertEqual(report["accepted_requests"], 2)
        self.assertEqual(source_coverage(rows, list(rows), selected)["fraction"], 0)
        records.extend(
            {"id": request["id"], "accepted": True, "text": "Cần kiểm tra tài khoản X."}
            for request in requests_for(noisy)
        )
        selected, _ = selected_rows(rows, records, self.tokenizer)
        self.assertEqual(source_coverage(rows, list(rows), selected)["fraction"], 1)
        records[-1]["accepted"] = False
        selected, _ = selected_rows(rows, records, self.tokenizer)
        self.assertNotIn(noisy["id"], selected)

    def test_assembly_rechecks_result_leakage_and_rejects_unknown_slots(self):
        request = next(requests_for(self.row))
        record = {"id": request["id"], "accepted": True, "text": "Số dư là 1739."}
        selected, report = selected_rows(
            {self.row["id"]: self.row}, [record], self.tokenizer
        )
        self.assertFalse(selected)
        self.assertEqual(report["rejected_requests"], {"current_result_value": 1})
        with self.assertRaisesRegex(ValueError, "Unknown or duplicate"):
            selected_rows({self.row["id"]: self.row}, [record, record], self.tokenizer)
        record["id"] = "unknown:4"
        with self.assertRaisesRegex(ValueError, "Unknown or duplicate"):
            selected_rows({self.row["id"]: self.row}, [record], self.tokenizer)


if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from v20_wording import (
    CHECKS,
    WORDING_SCHEMA,
    WordingTeacher,
    candidate_rows,
    collect,
    generate,
    intent_locked_request,
    load_requests,
    semantic_check,
)


def review(**changes):
    return json.dumps({k: True for k in CHECKS} | {"reason": "same request"} | changes)


class WordingTests(unittest.TestCase):
    def test_generation_shape_does_not_leak_into_review(self):
        teacher = object.__new__(WordingTeacher)
        teacher.tokenizer = Mock()
        teacher.tokenizer.apply_chat_template.return_value = "prompt"
        teacher.params = Mock(structured_outputs=None)
        teacher.model = Mock()
        teacher.model.generate.return_value = [
            SimpleNamespace(
                outputs=[SimpleNamespace(text="[]", finish_reason="stop", token_ids=[])]
            )
        ]
        module = SimpleNamespace(StructuredOutputsParams=SimpleNamespace)
        with patch.dict("sys.modules", {"vllm.sampling_params": module}):
            teacher.batch([[{"role": "user"}]], json_schema=WORDING_SCHEMA)
        constrained = teacher.model.generate.call_args.args[1]
        self.assertIsNot(constrained, teacher.params)
        self.assertEqual(constrained.structured_outputs.json, WORDING_SCHEMA)
        self.assertIsNone(teacher.params.structured_outputs)
        teacher.batch([[{"role": "user"}]])
        self.assertIs(teacher.model.generate.call_args.args[1], teacher.params)

    def test_malformed_object_outputs_remain_ineligible(self):
        row = {"id": "buy", "request": "Mua 2 vé.", "locked_values": ["2"]}
        kept, rejected = candidate_rows(
            row,
            json.dumps([{"action": "Hãy mua 2 vé."}, {"action": "Xin mua 2 vé."}]),
        )
        self.assertEqual(kept, [])
        self.assertEqual(rejected, ["0:invalid_string", "1:invalid_string"])

    def test_intent_locks_preserve_unvalued_second_action(self):
        original = {
            "id": "compound",
            "request": "Tìm sách Mây. Sau đó, xem vé rồi hủy vé duy nhất.",
            "locked_values": ["Mây"],
        }
        locked = intent_locked_request(original)
        kept, rejected = candidate_rows(
            locked,
            json.dumps(
                [
                    "Tìm sách Mây giúp tôi.",
                    "Tìm sách Mây giúp tôi. Sau đó, xem vé rồi hủy vé duy nhất.",
                ]
            ),
        )
        self.assertEqual(len(kept), 1)
        self.assertEqual(rejected, ["0:changed_slot"])
        self.assertEqual(original["locked_values"], ["Mây"])
        self.assertTrue(all(v in original["request"] for v in locked["locked_values"]))

    def test_intent_locks_preserve_write_and_daypart(self):
        for original, bad, good in (
            (
                "Đặt âm lượng thành 42.",
                "Giữ nguyên âm lượng ở 42.",
                "Đặt giúp tôi âm lượng thành 42.",
            ),
            (
                "Đặt lịch 9 giờ sáng; tôi chưa chọn ngày.",
                "Đặt lịch 9 giờ; tôi chưa chọn ngày.",
                "Đặt giúp tôi lịch 9 giờ sáng; tôi chưa chọn ngày.",
            ),
        ):
            with self.subTest(original=original):
                row = intent_locked_request(
                    {"id": "intent", "request": original, "locked_values": []}
                )
                kept, rejected = candidate_rows(row, json.dumps([bad, good]))
                self.assertEqual([r["request"] for r in kept], [good])
                self.assertEqual(rejected, ["0:changed_slot"])

    def test_intent_locks_preserve_repeated_actions_and_negation(self):
        row = intent_locked_request(
            {
                "id": "order",
                "request": "Xem vé rồi Xem lịch; không hủy.",
                "locked_values": [],
            }
        )
        kept, rejected = candidate_rows(
            row,
            json.dumps(
                ["Xem vé rồi đọc lịch; không hủy.", "Xem vé rồi Xem lịch; hãy hủy."]
            ),
        )
        self.assertEqual(kept, [])
        self.assertEqual(rejected, ["0:changed_slot", "1:changed_slot"])

    def test_review_fails_closed_for_drift_and_invalid_types(self):
        self.assertTrue(semantic_check(review()))
        for key in CHECKS:
            for value in (False, "true", 1, None):
                with self.subTest(key=key, value=value):
                    self.assertFalse(semantic_check(review(**{key: value})))
        for value in (None, "[]", "not json", review(reason="")):
            self.assertFalse(semantic_check(value))

    def test_request_input_rejects_oracle_duplicate_and_invalid_lock(self):
        row = {"id": "s1", "request": "Mua 2 vé.", "locked_values": ["2"]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "requests.json"
            for rows in (
                [row | {"reference_hash": "oracle"}],
                [row, row],
                [row | {"locked_values": ["3"]}],
            ):
                path.write_text(json.dumps(rows))
                with self.assertRaises(ValueError):
                    load_requests(path)

    def test_batch_keeps_order_and_rejects_truncation(self):
        teacher = object.__new__(WordingTeacher)
        teacher.tokenizer = Mock()
        teacher.tokenizer.apply_chat_template.side_effect = ["prompt1", "prompt2"]
        teacher.params = object()
        teacher.model = Mock()
        teacher.model.generate.return_value = [
            SimpleNamespace(
                outputs=[
                    SimpleNamespace(text=text, finish_reason=reason, token_ids=[1])
                ]
            )
            for text, reason in [("first", "stop"), ("second", "length")]
        ]
        result = teacher.batch([[{"role": "user"}], [{"role": "user"}]])
        self.assertEqual(result[0]["response"], "first")
        self.assertIsNone(result[1]["response"])
        self.assertEqual(result[1]["error"], "truncated")
        self.assertEqual(
            teacher.model.generate.call_args.args[0], ["prompt1", "prompt2"]
        )

    def test_generation_collection_preserves_slots_and_quarantines(self):
        rows = [
            {
                "id": "draft",
                "request": "Soạn bản nháp cho Mai.",
                "locked_values": ["Mai"],
            },
            {"id": "buy", "request": "Mua 2 vé.", "locked_values": ["2"]},
        ]
        backend = Mock()
        backend.batch.side_effect = [
            [
                {
                    "response": json.dumps(
                        ["Hãy soạn bản nháp cho Mai.", "Gửi bản nháp cho Mai."]
                    ),
                    "error": None,
                },
                {
                    "response": json.dumps(
                        ["Mua giúp tôi 2 vé.", "Mua giúp tôi 3 vé."]
                    ),
                    "error": None,
                },
            ],
            [
                {"response": review(), "error": None},
                {"response": review(same_actions=False), "error": None},
                {"response": review(), "error": None},
            ],
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "requests.json"
            request_path.write_text(json.dumps(rows))
            generate(rows, backend, root)
            report = collect(request_path, root / "attempts.jsonl", root / "collected")
            self.assertEqual(report["attempted"], 2)
            self.assertEqual(report["lexical_candidates"], 3)
            self.assertEqual(report["semantic_candidates"], 2)
            self.assertEqual(report["eligible_rewrites"], 0)
            candidates = json.loads(
                (root / "collected/quarantined-candidates.json").read_text()
            )
            self.assertEqual([r["parent"] for r in candidates], ["draft", "buy"])
            records = [
                json.loads(s)
                for s in (root / "attempts.jsonl").read_text().splitlines()
            ]
            records[0]["candidates"][0]["request"] = "Gửi bản nháp cho Mai."
            (root / "tampered.jsonl").write_text(
                "\n".join(json.dumps(r) for r in records)
            )
            with self.assertRaisesRegex(ValueError, "identity/text"):
                collect(request_path, root / "tampered.jsonl", root / "tampered-result")
            self.assertFalse((root / "tampered-result").exists())

    def test_completed_microbatch_survives_later_failure(self):
        rows = [
            {"id": str(i), "request": "Mua 2 vé.", "locked_values": ["2"]}
            for i in range(2)
        ]
        backend = Mock()
        backend.batch.side_effect = [
            [
                {
                    "response": json.dumps(["Hãy mua 2 vé.", "Xin mua 2 vé."]),
                    "error": None,
                }
            ],
            [{"response": review(), "error": None}],
            [{"response": review(), "error": None}],
            RuntimeError("deadline"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            with self.assertRaisesRegex(RuntimeError, "deadline"):
                generate(rows, backend, path, batch_size=1)
            saved = [
                json.loads(s)
                for s in (path / "attempts.jsonl").read_text().splitlines()
            ]
            self.assertEqual([r["id"] for r in saved], ["0"])


if __name__ == "__main__":
    unittest.main()

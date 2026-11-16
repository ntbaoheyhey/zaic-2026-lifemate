import copy
import unittest

from test_baseline import FakeEnv
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import run_agent
from lifemate.phone_digits import repair_phone_digits
from lifemate.pipeline import run_sample


class PhoneDigitTests(unittest.TestCase):
    def setUp(self):
        self.text = "Gọi cho An số không chín một hai, ba bốn năm, sáu bảy tám nhé."
        self.action = {
            "name": "phone.call",
            "arguments": {"phone_number": "0999999999"},
        }

    def test_copies_every_digit_and_retains_leading_zero(self):
        for text in [self.text, "Gọi An số 0912, 345, 678 nhé."]:
            with self.subTest(text=text):
                sample = {"request": text}
                before = copy.deepcopy((sample, self.action))
                call, reason = repair_phone_digits(self.action, sample)
                self.assertEqual(call["arguments"], {"phone_number": "0912345678"})
                self.assertEqual(reason["source"], "current_request")
                self.assertEqual((sample, self.action), before)

    def test_explicit_number_replaces_inferred_contact_and_preserves_content(self):
        action = {
            "name": "sms.send",
            "arguments": {"contact_id": "guessed", "content": "See you tomorrow"},
        }
        call, _ = repair_phone_digits(
            action, {"request": self.text.replace("Gọi", "Nhắn")}
        )
        self.assertEqual(
            call["arguments"],
            {"phone_number": "0912345678", "content": "See you tomorrow"},
        )

    def test_does_not_take_numbers_from_labels_history_or_context(self):
        sample = {
            "request": "Gọi cho An đi.",
            "history": [{"role": "user", "text": self.text}],
            "label": {"request": self.text},
            "context": {"notes": self.text},
            "fewshot": [{"request": self.text}],
        }
        self.assertEqual(repair_phone_digits(self.action, sample), (self.action, None))

    def test_ambiguous_or_non_recipient_text_is_unchanged(self):
        cases = [
            "Gọi An số 0912345678 hoặc 0987654321.",
            "Gọi An rồi gọi Bình số 0912345678.",
            "Nhắn An số 0912345678 rồi gọi Bình.",
            "Nhắn An nội dung gọi 0912345678.",
            'Nhắn An: "gọi 0912345678".',
            '"Gọi cho An số 0912345678" là ví dụ.',
            "Đừng gọi số 0912345678.",
            "Không cần gọi số 0912345678.",
            "Số 0912345678 là của An. Gọi Bình.",
            "Gọi số một hai ba.",
            "Gọi số 0912345678 triệu.",
            "Gọi số 0912345678901234.",
            "Gọi số 84912345678.",
            "Gọi An số không chín một hai ba bốn năm sáu bảy mươi.",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(
                    repair_phone_digits(self.action, {"request": text}),
                    (self.action, None),
                )

    def test_never_creates_calls_or_fills_unspecified_targets(self):
        for action in [
            {"name": "contacts.update", "arguments": {"phone_number": "wrong"}},
            {"name": "phone.call", "arguments": {}},
            {"name": "phone.call", "arguments": {"phone_number": "0912345678"}},
            {
                "name": "phone.call",
                "arguments": {"phone_number": "wrong", "contact_id": "x"},
            },
        ]:
            with self.subTest(action=action):
                self.assertEqual(
                    repair_phone_digits(action, {"request": self.text}), (action, None)
                )

    def test_native_executes_repair_and_records_actual_call_without_extra_generation(
        self,
    ):
        sample = {
            "request": self.text,
            "context": {"installed_apps": {"phone": {"tools": ["phone.call"]}}},
            "history": [],
        }
        catalog = {
            "phone.call": {
                "name": "phone.call",
                "parameters": {"properties": {"phone_number": {"type": "string"}}},
            }
        }
        for enabled in [False, True]:
            env = FakeEnv()
            backend = NativeBackend([xml("phone.call", phone_number="0999999999"), ""])
            pred, _ = run_agent(
                sample, catalog, env, backend, phone_digit_grounding=enabled
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(pred["tool_calls"]), 1)
            self.assertEqual(len(backend.messages), 2)
            self.assertEqual(
                pred["tool_calls"][0]["arguments"]["phone_number"],
                "0912345678" if enabled else "0999999999",
            )
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                catalog,
                FakeEnv(),
                backend,
                phone_digit_grounding=True,
            )

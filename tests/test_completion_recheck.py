import copy
import unittest
from unittest.mock import patch

from test_baseline import FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.completion_recheck import ACTION_CUES, completion_feedback
from lifemate.native_agent import run_agent
from lifemate.pipeline import run_sample

CATALOG = {
    name: {
        "name": name,
        "kind": "write",
        "description": name,
        "parameters": {"properties": {}},
    }
    for _, names in ACTION_CUES
    for name in names
}
CATALOG["phone.recent_calls"] = {
    "name": "phone.recent_calls",
    "kind": "read",
    "description": "Recent calls",
    "parameters": {"properties": {}},
}
CATALOG["sys.ask_missing_info"] = {
    "name": "sys.ask_missing_info",
    "kind": "system",
    "description": "Ask",
    "parameters": {"properties": {"tool_name": {}, "params": {}}},
}


def request(text):
    value = copy.deepcopy(item())
    value["request"] = text
    value["context"]["installed_apps"] = {"test": {"tools": list(CATALOG)}}
    return value


class CompletionRecheckTests(unittest.TestCase):
    def test_language_cues_use_available_write_tools(self):
        cases = [
            ("Nhắc tôi tưới cây", "reminders.create"),
            ("Đặt báo thức sáng mai", "alarm.create"),
            ("Gọi lại cho người vừa gọi", "phone.call"),
            ("Nhắn một tin cho bạn", "sms.send"),
            ("Trả lời thư giúp tôi", "email.reply"),
            ("Trả hai hoá đơn điện", "bill_payment.pay"),
            ("Bật tự động thanh toán", "bill_payment.schedule_autopay"),
            ("Lưu một ghi chú", "notes.create"),
            ("Thêm việc mua sữa", "tasks.add"),
            ("Gạch việc mua sữa", "tasks.complete"),
            ("Đặt một vé giúp tôi", "flights.book"),
            ("Giữ một cuốn sách", "library.reserve"),
            ("Theo dõi kênh này", "podcast_radio.subscribe"),
            ("Mở cho tôi nghe một bài", "music.play"),
            ("Ghi số phút học hôm nay", "learning.log_progress"),
            ("Gửi vị trí của tôi", "chat_ott.send_location"),
            ("Huỷ gói đã chọn", "subscriptions.cancel"),
            ("Ghi hình chương trình tối nay", "tv.record"),
            ("Cài cảnh báo tiền điện", "home_energy.set_alert"),
            ("Tạo lịch hẹn mới", "calendar.create_event"),
        ]
        self.assertEqual(len(cases), len(ACTION_CUES))
        for text, tool in cases:
            with self.subTest(text=text):
                result = completion_feedback(request(text), [], CATALOG, {tool})
                self.assertEqual(result["candidate_tools"], [tool])

    def test_no_new_authority_from_history_or_hidden_fields(self):
        value = request("Cảm ơn em")
        value["history"] = [{"role": "user", "text": "Nhắc tôi tưới cây"}]
        value["label"] = {"request": "Nhắc tôi tưới cây"}
        self.assertIsNone(completion_feedback(value, [], CATALOG, set(CATALOG)))

    def test_no_recheck_for_negation_retraction_or_status_question(self):
        for text in [
            "Đừng nhắc tôi nữa",
            "Chưa cần gọi lại",
            "Khoan đặt vé",
            "Định ghi hình nhưng thôi khỏi",
            "Nhắn tin, à bỏ đi không cần nữa",
            "Đã nhắn tin chưa?",
            "Có nhắc tôi rồi không?",
            "Thời tiết thế nào?",
            "Lịch đang bị huỷ thì khôi phục lại",
        ]:
            with self.subTest(text=text):
                self.assertIsNone(
                    completion_feedback(request(text), [], CATALOG, set(CATALOG))
                )

    def test_conditional_action_retains_option_to_stop(self):
        result = completion_feedback(
            request("Nếu trời mưa thì nhắc tôi mang dù, không thì thôi"),
            [],
            CATALOG,
            set(CATALOG),
        )
        self.assertIn("điều kiện không thoả", result["content"])

    def test_use_and_payment_words_are_not_negation(self):
        result = completion_feedback(
            request("Dùng ngân hàng thanh toán khoản hoá đơn đó"),
            [],
            CATALOG,
            {"bill_payment.pay"},
        )
        self.assertEqual(result["candidate_tools"], ["bill_payment.pay"])

    def test_unavailable_or_unknown_tool_kind_fails_closed(self):
        value = request("Gọi lại số đó")
        self.assertIsNone(
            completion_feedback(value, [], CATALOG, {"phone.recent_calls"})
        )
        for name in ["phone.call", "sys.ask_missing_info", "unknown"]:
            with self.subTest(name=name):
                self.assertIsNone(
                    completion_feedback(value, [{"name": name}], CATALOG, set(CATALOG))
                )

    def test_empty_recheck_can_produce_actual_call(self):
        env = FakeEnv()
        backend = NativeBackend(["", xml("reminders.create"), ""])
        prediction, trace = run_agent(
            request("Nhắc tôi tưới cây"), CATALOG, env, backend, completion_recheck=True
        )
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertEqual(
            [c["name"] for c in env.get_tool_calls()], ["reminders.create"]
        )
        self.assertEqual(sum("completion_recheck" in e for e in trace["trace"]), 1)

    def test_read_then_stop_is_rechecked_once_and_may_remain_empty(self):
        env = FakeEnv()
        backend = NativeBackend([xml("phone.recent_calls"), "", ""])
        prediction, trace = run_agent(
            request("Gọi lại số đó"), CATALOG, env, backend, completion_recheck=True
        )
        self.assertEqual(len(backend.messages), 3)
        self.assertEqual(
            [c["name"] for c in prediction["tool_calls"]], ["phone.recent_calls"]
        )
        self.assertEqual(trace["stop_reason"], "final_text")

    def test_default_does_not_recheck(self):
        backend = NativeBackend([""])
        run_agent(request("Nhắc tôi tưới cây"), CATALOG, FakeEnv(), backend)
        self.assertEqual(len(backend.messages), 1)

    def test_time_step_and_call_limits_admit_no_extra_generation(self):
        for options in [{"timeout": 5}, {"max_steps": 1}, {"max_calls": 0}]:
            with self.subTest(options=options):
                backend = NativeBackend([""])
                run_agent(
                    request("Nhắc tôi tưới cây"),
                    CATALOG,
                    FakeEnv(),
                    backend,
                    completion_recheck=True,
                    **options,
                )
                self.assertEqual(len(backend.messages), 1)
        with patch("lifemate.native_agent.time.monotonic", return_value=100):
            backend = NativeBackend([""])
            run_agent(
                request("Nhắc tôi tưới cây"),
                CATALOG,
                FakeEnv(),
                backend,
                completion_recheck=True,
                soft_deadline=105,
            )
            self.assertEqual(len(backend.messages), 1)

    def test_non_native_pipeline_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                {},
                FakeEnv(),
                NativeBackend([]),
                completion_recheck=True,
            )

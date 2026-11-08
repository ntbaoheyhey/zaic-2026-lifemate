import copy
import unittest

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import build_messages, run_agent
from lifemate.pipeline import run_sample
from lifemate.request_revision import REQUEST_REVISION, request_revision


def request(text):
    value = item()
    value["request"] = text
    return value


class RequestRevisionTests(unittest.TestCase):
    def test_retracted_and_replaced_clauses(self):
        for text in (
            "Tắt đèn, à không, cứ để sáng. Bật quạt nữa.",
            "Gạch việc mua sữa, à nhầm, việc trả sách mới đúng.",
            "Đặt món cá… thôi khỏi, tôi về nhà. Đổi voucher giúp tôi.",
            "Tắt đèn, ấy quên, thôi đừng tắt, bật quạt thôi.",
            "Đặt ghế xanh, à không, ghế đỏ.",
        ):
            with self.subTest(text=text):
                self.assertEqual(request_revision(request(text)), REQUEST_REVISION)

    def test_ordinary_negation_and_incomplete_repairs_abstain(self):
        for text in (
            None,
            123,
            "Bật đèn",
            "Đừng tắt đèn",
            "Nếu không đủ thì thôi, khỏi chuyển tiền",
            "Thôi khỏi bật đèn",
            "Tắt đèn, à không",
        ):
            self.assertEqual(request_revision(request(text)), "")

    def test_quote_history_and_label_cannot_trigger(self):
        value = request('Gửi tin "Tắt đèn, à không, để sáng"')
        value["history"] = [{"role": "user", "text": "Tắt đèn, à không, để sáng"}]
        value["label"] = {"secret": "Tắt đèn, à không, để sáng"}
        self.assertEqual(request_revision(value), "")
        value["request"] = "Bật quạt"
        self.assertEqual(request_revision(value), "")

    def test_opt_in_changes_only_system_instruction(self):
        value = request("Tắt đèn, à không, bật đèn")
        value["label"] = {"secret": "DO_NOT_READ_LABEL"}
        before = copy.deepcopy(value)
        control = build_messages(value)
        candidate = build_messages(value, request_revision_prompt=True)
        self.assertEqual(value, before)
        self.assertEqual(candidate[1:], control[1:])
        self.assertEqual(
            candidate[0]["content"].replace(REQUEST_REVISION, ""),
            control[0]["content"],
        )
        self.assertNotIn("DO_NOT_READ_LABEL", str(candidate))
        self.assertEqual(
            build_messages(request("Bật đèn")),
            build_messages(request("Bật đèn"), request_revision_prompt=True),
        )

    def test_native_calls_and_observations_are_preserved(self):
        outcomes = []
        for enabled in (False, True):
            backend = NativeBackend(
                [xml("light.list"), xml("light.set", id="l1", power="on"), ""]
            )
            env = FakeEnv()
            pred, trace = run_agent(
                request("Tắt đèn, à không, bật đèn"),
                CATALOG,
                env,
                backend,
                request_revision_prompt=enabled,
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(backend.messages), 3)
            self.assertEqual(
                "SỬA LỜI TRONG YÊU CẦU" in backend.messages[0][0]["content"],
                enabled,
            )
            outcomes.append((pred, trace["stop_reason"]))
        self.assertEqual(outcomes[0], outcomes[1])

    def test_no_automatic_retry_or_call_injection(self):
        backend = NativeBackend([""])
        pred, _ = run_agent(
            request("Tắt đèn, à không, bật đèn"),
            CATALOG,
            FakeEnv(),
            backend,
            request_revision_prompt=True,
        )
        self.assertEqual(pred["tool_calls"], [])
        self.assertEqual(len(backend.messages), 1)

    def test_other_controllers_refuse_flag(self):
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                NativeBackend([]),
                request_revision_prompt=True,
            )

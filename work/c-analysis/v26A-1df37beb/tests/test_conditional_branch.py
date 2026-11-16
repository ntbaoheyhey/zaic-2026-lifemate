import copy
import unittest

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.conditional_branch import CONDITIONAL_BRANCH, conditional_branch
from lifemate.native_agent import build_messages, run_agent
from lifemate.pipeline import run_sample


def request(text):
    value = item()
    value["request"] = text
    return value


class ConditionalBranchTests(unittest.TestCase):
    def test_explicit_conditions_and_unicode(self):
        for text in (
            "Nếu trời mưa thì gọi xe, không thì đi bộ",
            "Số dư đủ thì trả, không đủ thì nhắc mai nạp",
            "Giá bán trên một triệu thì nhắc tôi",
            "Giá bán trên 10 thì nhắc tôi",
            "Trúng thì thêm việc, trật thì bỏ",
        ):
            with self.subTest(text=text):
                self.assertEqual(conditional_branch(request(text)), CONDITIONAL_BRANCH)

    def test_no_history_labels_or_quoted_instruction_trigger(self):
        for text in (
            None,
            123,
            "Bật đèn",
            "Thế thì bật đèn đi",
            'Gửi "Nếu mưa thì về"',
        ):
            value = request(text)
            value["history"] = [{"role": "user", "text": "Nếu mưa thì gọi xe"}]
            value["label"] = {"secret": "Nếu mưa thì gọi xe"}
            self.assertEqual(conditional_branch(value), "")

    def test_only_opted_in_system_instruction_changes(self):
        value = request("Nếu đèn tắt thì bật lên")
        value["label"] = {"secret": "DO_NOT_READ_LABEL"}
        before = copy.deepcopy(value)
        control = build_messages(value)
        candidate = build_messages(value, conditional_branch_prompt=True)
        self.assertEqual(value, before)
        self.assertEqual(candidate[1:], control[1:])
        self.assertEqual(
            candidate[0]["content"].replace(CONDITIONAL_BRANCH, ""),
            control[0]["content"],
        )
        self.assertNotIn("DO_NOT_READ_LABEL", str(candidate))
        self.assertEqual(
            build_messages(request("Bật đèn")),
            build_messages(request("Bật đèn"), conditional_branch_prompt=True),
        )

    def test_actual_calls_and_observations_remain_native(self):
        outcomes = []
        for enabled in (False, True):
            backend = NativeBackend(
                [xml("light.list"), xml("light.set", id="l1", power="on"), ""]
            )
            env = FakeEnv()
            pred, trace = run_agent(
                request("Nếu đèn tắt thì bật lên"),
                CATALOG,
                env,
                backend,
                conditional_branch_prompt=enabled,
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(backend.messages), 3)
            self.assertEqual(
                "NHÁNH ĐIỀU KIỆN" in backend.messages[0][0]["content"], enabled
            )
            outcomes.append((pred, trace["stop_reason"]))
        self.assertEqual(outcomes[0], outcomes[1])

    def test_no_forced_retry_after_model_finishes(self):
        backend = NativeBackend([""])
        pred, _ = run_agent(
            request("Nếu đèn tắt thì bật lên"),
            CATALOG,
            FakeEnv(),
            backend,
            conditional_branch_prompt=True,
        )
        self.assertEqual(pred["tool_calls"], [])
        self.assertEqual(len(backend.messages), 1)

    def test_non_native_controller_refuses_flag(self):
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                NativeBackend([]),
                conditional_branch_prompt=True,
            )

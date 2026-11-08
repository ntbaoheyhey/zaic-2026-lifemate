import copy
import unittest

from submission_entrypoint import runtime_config
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.appliance_delay import APPLIANCE_DELAY, appliance_delay
from lifemate.native_agent import build_messages, run_agent
from lifemate.pipeline import run_sample


def request(text):
    value = item()
    value["request"] = text
    value["context"]["installed_apps"]["appliances"] = {
        "tools": ["appliances.start_cycle"]
    }
    return value


class ApplianceDelayTests(unittest.TestCase):
    def test_explicit_scheduling_and_visible_dependency_cues(self):
        for text in (
            "Đợi tới giờ báo thức rồi chạy máy giặt.",
            "Thêm lịch chiều nay, hẹn máy giặt chạy đúng giờ đó.",
            "Hẹn nồi nấu cháo đúng giờ người nhà dặn.",
            "Chờ tới giờ hẵng rửa chén.",
            "Hẹn máy sấy chạy sau một giờ.",
        ):
            self.assertEqual(appliance_delay(request(text)), APPLIANCE_DELAY)

    def test_normal_requests_and_missing_tools_abstain(self):
        for text in (None, 123, "Giặt đồ ngay", "Hẹn lịch bác sĩ", "Xem giờ báo thức"):
            self.assertEqual(appliance_delay(request(text)), "")
        value = request("Hẹn máy giặt chạy đúng giờ đó")
        del value["context"]["installed_apps"]["appliances"]
        self.assertEqual(appliance_delay(value), "")

    def test_quotes_history_and_labels_cannot_trigger_or_supply_time(self):
        value = request('Gửi tin "Hẹn máy giặt chạy đúng giờ đó"')
        value["history"] = [{"role": "user", "text": "Hẹn máy chạy sau một giờ"}]
        value["label"] = {"delay_minutes": "FORBIDDEN_LABEL"}
        self.assertEqual(appliance_delay(value), "")
        value["request"] = "Giặt ngay"
        self.assertEqual(appliance_delay(value), "")
        value["request"] = "Hẹn máy giặt chạy đúng giờ đó"
        self.assertEqual(appliance_delay(value), APPLIANCE_DELAY)
        self.assertNotIn("FORBIDDEN_LABEL", appliance_delay(value))

    def test_opt_in_adds_only_fixed_system_instruction(self):
        value = request("Hẹn máy giặt chạy đúng giờ đó")
        before = copy.deepcopy(value)
        control = build_messages(value)
        candidate = build_messages(value, appliance_delay_prompt=True)
        self.assertEqual(value, before)
        self.assertEqual(candidate[1:], control[1:])
        self.assertEqual(
            candidate[0]["content"].replace(APPLIANCE_DELAY, ""),
            control[0]["content"],
        )
        value["request"] = "Giặt ngay"
        self.assertEqual(
            build_messages(value), build_messages(value, appliance_delay_prompt=True)
        )

    def test_native_actual_calls_remain_unchanged(self):
        catalog = {
            **CATALOG,
            "appliances.start_cycle": {
                "name": "appliances.start_cycle",
                "parameters": {"properties": {}},
            },
        }
        outcomes = []
        for enabled in (False, True):
            backend = NativeBackend(
                [xml("light.list"), xml("light.set", id="l1", power="on"), ""]
            )
            env = FakeEnv()
            pred, trace = run_agent(
                request("Hẹn máy giặt chạy đúng giờ đó; bật đèn"),
                catalog,
                env,
                backend,
                appliance_delay_prompt=enabled,
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(backend.messages), 3)
            self.assertEqual(
                APPLIANCE_DELAY in backend.messages[0][0]["content"], enabled
            )
            outcomes.append((pred, trace["stop_reason"]))
        self.assertEqual(outcomes[0], outcomes[1])

    def test_no_read_or_retry_is_inserted(self):
        backend = NativeBackend([""])
        pred, _ = run_agent(
            request("Hẹn máy giặt chạy đúng giờ đó"),
            CATALOG,
            FakeEnv(),
            backend,
            appliance_delay_prompt=True,
        )
        self.assertEqual(pred["tool_calls"], [])
        self.assertEqual(len(backend.messages), 1)

    def test_runtime_boolean_and_controller_constraints(self):
        self.assertTrue(
            runtime_config({"appliance_delay_prompt": True})["appliance_delay_prompt"]
        )
        with self.assertRaises(ValueError):
            runtime_config({"appliance_delay_prompt": "true"})
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample({}, "train", ".", {}, None, None, appliance_delay_prompt=True)

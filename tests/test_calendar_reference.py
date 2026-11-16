import copy
import json
import unittest

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.calendar_reference import calendar_reference
from lifemate.native_agent import build_messages, run_agent
from lifemate.pipeline import run_sample


def request(text, clock="2028-01-02T23:30:00+07:00", timezone="Asia/Ho_Chi_Minh"):
    value = item()
    value["request"] = text
    value["context"].update(current_time=clock, timezone=timezone)
    return value


def facts(value):
    return json.loads(calendar_reference(value).rsplit("\n", 1)[1])


class CalendarReferenceTests(unittest.TestCase):
    def test_week_rollover_and_requested_weekdays_only(self):
        data = facts(request("Nhắc vào thứ hai tuần sau và chủ nhật này"))
        self.assertEqual(data["thứ hai"]["tuần này"], "2027-12-27")
        self.assertEqual(data["thứ hai"]["tuần sau"], "2028-01-03")
        self.assertEqual(data["chủ nhật"]["tuần này"], "2028-01-02")
        self.assertEqual(set(data), {"hôm nay", "thứ hôm nay", "thứ hai", "chủ nhật"})

    def test_leap_year_and_visible_timezone(self):
        data = facts(request("thứ 3", "2028-02-28T23:00:00Z"))
        self.assertEqual(data["hôm nay"], "2028-02-29")
        self.assertEqual(data["thứ ba"]["tuần này"], "2028-02-29")
        self.assertEqual(data["thứ ba"]["tuần sau"], "2028-03-07")

    def test_no_clock_no_timezone_and_history_only_abstain(self):
        for clock, zone in [
            ("bad", "Asia/Ho_Chi_Minh"),
            ("2028-01-02T10:00:00", "UTC"),
            (None, "UTC"),
            ("2028-01-02T10:00:00Z", "invalid-zone"),
        ]:
            with self.subTest(clock=clock, timezone=zone):
                self.assertEqual(
                    calendar_reference(request("chủ nhật", clock, zone)), ""
                )
        value = request("Bật đèn")
        value["history"] = [{"role": "user", "text": "Nhắc vào thứ sáu tuần sau"}]
        value["label"] = {"secret": "chủ nhật"}
        self.assertEqual(calendar_reference(value), "")

    def test_only_opted_in_system_facts_change(self):
        value = request("Thứ tư và THỨ 4, chủ nhật")
        value["label"] = {"secret": "DO_NOT_READ_LABEL"}
        before = copy.deepcopy(value)
        control = build_messages(value)
        candidate = build_messages(value, calendar_reference_prompt=True)
        self.assertEqual(value, before)
        self.assertEqual(candidate[1:], control[1:])
        self.assertEqual(
            candidate[0]["content"].replace(calendar_reference(value), ""),
            control[0]["content"],
        )
        self.assertNotIn("DO_NOT_READ_LABEL", str(candidate))
        self.assertEqual(len(facts(value)), 4)
        self.assertEqual(
            build_messages(request("Bật đèn")),
            build_messages(request("Bật đèn"), calendar_reference_prompt=True),
        )

    def test_actual_calls_are_unchanged_and_hidden_state_not_read(self):
        outcomes = []
        for enabled in (False, True):
            backend = NativeBackend(
                [xml("light.list"), xml("light.set", id="l1", power="on"), ""]
            )
            env = FakeEnv()
            pred, trace = run_agent(
                request("Bật đèn thứ sáu"),
                CATALOG,
                env,
                backend,
                calendar_reference_prompt=enabled,
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(backend.messages), 3)
            self.assertEqual(
                "LỊCH THAM CHIẾU" in backend.messages[0][0]["content"], enabled
            )
            outcomes.append((pred, trace["stop_reason"]))
        self.assertEqual(outcomes[0], outcomes[1])

    def test_non_native_controller_refuses_flag(self):
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                NativeBackend([]),
                calendar_reference_prompt=True,
            )

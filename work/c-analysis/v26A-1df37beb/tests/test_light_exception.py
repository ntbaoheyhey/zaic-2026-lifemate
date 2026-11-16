import copy
import unittest

from test_baseline import FakeEnv
from test_native_agent import NativeBackend, xml

from lifemate.light_exception import blocked_light
from lifemate.native_agent import run_agent
from lifemate.pipeline import run_sample

READ = {"name": "smart_home.get_status", "arguments": {}}
ACTION = {
    "name": "smart_home.light_set",
    "arguments": {"device_id": "lamp_x", "power": "off"},
}
DEVICES = [
    {
        "id": "lamp_x",
        "type": "light",
        "room": "studio",
        "floor": 9,
        "state": {"power": "on"},
    },
    {
        "id": "fan_x",
        "type": "fan",
        "room": "studio",
        "floor": 9,
        "state": {"power": "on"},
    },
    {
        "id": "lamp_y",
        "type": "light",
        "room": "hall",
        "floor": 9,
        "state": {"power": "on"},
    },
]
OBS = [(READ, {"ok": True, "devices": DEVICES})]
ITEM = {
    "request": "Tắt hết đèn tầng chín, trừ phòng nào đang bật quạt thì cứ để đèn đó.",
    "history": [],
    "context": {
        "installed_apps": {
            "smart_home": {"tools": ["smart_home.get_status", "smart_home.light_set"]}
        }
    },
}
CATALOG = {
    "smart_home.get_status": {
        "name": "smart_home.get_status",
        "kind": "read",
        "parameters": {"properties": {}},
    },
    "smart_home.light_set": {
        "name": "smart_home.light_set",
        "kind": "write",
        "parameters": {
            "properties": {
                "device_id": {"type": "string", "x-ref": "smart_home.devices"},
                "power": {"type": "string"},
            }
        },
    },
}


class DeviceEnv(FakeEnv):
    def call(self, name, args):
        super().call(name, args)
        if name == "smart_home.get_status":
            return {"ok": True, "devices": copy.deepcopy(DEVICES)}
        return {"ok": True}


class LightExceptionTests(unittest.TestCase):
    def test_current_observation_blocks_without_mutation(self):
        before = copy.deepcopy((ACTION, ITEM, OBS))
        self.assertEqual(
            blocked_light(ACTION, ITEM, OBS)["condition_device_id"], "fan_x"
        )
        self.assertEqual((ACTION, ITEM, OBS), before)

    def test_climate_uses_explicit_active_mode(self):
        obs = copy.deepcopy(OBS)
        device = obs[0][1]["devices"][1]
        device.update(type="climate", state={"mode": "cool"})
        item = {**ITEM, "request": ITEM["request"].replace("quạt", "điều hoà")}
        self.assertIsNotNone(blocked_light(ACTION, item, obs))
        for state in ({"mode": "off"}, {}, {"mode": "unknown"}):
            device["state"] = state
            self.assertIsNone(blocked_light(ACTION, item, obs))

    def test_other_room_floor_and_inactive_condition_preserve_call(self):
        for change in ({"room": "hall"}, {"floor": 8}, {"state": {"power": "off"}}):
            obs = copy.deepcopy(OBS)
            obs[0][1]["devices"][1].update(change)
            self.assertIsNone(blocked_light(ACTION, ITEM, obs))

    def test_missing_failed_duplicate_and_stale_status_abstain(self):
        for obs in (
            [],
            [(READ, {"ok": False})],
            [(READ, {"ok": True, "devices": [*DEVICES, DEVICES[0]]})],
            [*OBS, ({"name": "smart_home.fan_set"}, {"ok": True})],
            [*OBS, (READ, {"ok": False})],
        ):
            self.assertIsNone(blocked_light(ACTION, ITEM, obs))
        self.assertIsNotNone(
            blocked_light(ACTION, ITEM, [*OBS, (ACTION, {"ok": True})])
        )

    def test_quotes_negative_and_ambiguous_conditions_abstain(self):
        for request in (
            'Gửi "' + ITEM["request"] + '"',
            "Đừng tắt hết đèn, phòng nào đang bật quạt thì để nguyên.",
            "Tắt hết đèn, phòng nào chưa bật quạt thì để nguyên.",
            "Tắt hết đèn, phòng nào đang bật quạt và đang bật máy lạnh thì để nguyên.",
            "Tắt hết đèn, à nhầm thôi đừng tắt, phòng nào đang bật quạt thì để nguyên.",
            "Tắt hết đèn, rồi bật quạt.",
            "Tắt hết đèn, phòng nào đang bật quạt thì để tôi biết.",
        ):
            with self.subTest(request=request):
                self.assertIsNone(
                    blocked_light(ACTION, {**ITEM, "request": request}, OBS)
                )

    def test_other_actions_unknown_target_and_hidden_inputs_ignored(self):
        for action in (
            {"name": "smart_home.fan_set", "arguments": ACTION["arguments"]},
            {
                "name": ACTION["name"],
                "arguments": {"device_id": "lamp_x", "power": "on"},
            },
            {
                "name": ACTION["name"],
                "arguments": {"device_id": "unknown", "power": "off"},
            },
            {"name": ACTION["name"], "arguments": None},
        ):
            self.assertIsNone(blocked_light(action, ITEM, OBS))
        item = {
            **ITEM,
            "label": {"devices": DEVICES},
            "history": [
                {"role": "assistant", "tool_calls": [READ], "tool_results": [OBS[0][1]]}
            ],
        }
        self.assertIsNone(blocked_light(ACTION, item, []))

    def test_controller_truthful_rejection_then_actual_remaining_action(self):
        backend = NativeBackend(
            [
                xml("smart_home.get_status"),
                xml("smart_home.light_set", device_id="lamp_x", power="off"),
                xml("smart_home.light_set", device_id="lamp_y", power="off"),
                "",
            ]
        )
        env = DeviceEnv()
        pred, trace = run_agent(ITEM, CATALOG, env, backend, light_exception_guard=True)
        self.assertEqual(
            pred["tool_calls"],
            [
                READ,
                {
                    "name": "smart_home.light_set",
                    "arguments": {"device_id": "lamp_y", "power": "off"},
                },
            ],
        )
        self.assertEqual(pred["tool_calls"], env.get_tool_calls())
        self.assertTrue(any(event.get("light_exception") for event in trace["trace"]))
        self.assertIn('"not_executed": true', str(backend.messages))

    def test_default_off_and_native_only(self):
        env = DeviceEnv()
        pred, _ = run_agent(
            ITEM,
            CATALOG,
            env,
            NativeBackend(
                [
                    xml("smart_home.get_status"),
                    xml("smart_home.light_set", device_id="lamp_x", power="off"),
                    "",
                ]
            ),
        )
        self.assertEqual(pred["tool_calls"], [READ, ACTION])
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                DeviceEnv(),
                NativeBackend([]),
                light_exception_guard=True,
            )

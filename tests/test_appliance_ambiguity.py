import copy
import unittest

from test_baseline import FakeEnv
from test_native_agent import NativeBackend, xml

from lifemate.appliance_ambiguity import clarify_appliance
from lifemate.native_agent import run_agent
from lifemate.pipeline import run_sample

DEVICES = [
    {
        "id": "device_a",
        "name": "máy giặt cửa ngang",
        "type": "washer",
        "room": "phòng giặt",
        "state": {"status": "running"},
    },
    {
        "id": "device_b",
        "name": "máy giặt cửa trên",
        "type": "washer",
        "room": "sân sau",
        "state": {"status": "running"},
    },
]
LIST = {"name": "appliances.list", "arguments": {}}
ACTION = {"name": "appliances.stop", "arguments": {"appliance_id": "device_a"}}
OBS = [(LIST, {"ok": True, "appliances": DEVICES})]
ITEM = {
    "request": "Dừng cái máy đang giặt khăn giúp tôi",
    "history": [],
    "context": {
        "installed_apps": {
            "appliances": {"tools": ["appliances.list", "appliances.stop"]}
        }
    },
}
CATALOG = {
    "appliances.list": {
        "name": "appliances.list",
        "kind": "read",
        "parameters": {"properties": {}},
    },
    "appliances.stop": {
        "name": "appliances.stop",
        "kind": "write",
        "parameters": {
            "properties": {
                "appliance_id": {"type": "string", "x-ref": "appliances.appliances"}
            }
        },
    },
    "sys.ask_missing_info": {
        "name": "sys.ask_missing_info",
        "parameters": {
            "properties": {"tool_name": {"type": "string"}, "params": {"type": "array"}}
        },
    },
}


def historical():
    value = copy.deepcopy(ITEM)
    value["history"] = [
        {
            "role": "assistant",
            "text": "",
            "tool_calls": [LIST],
            "tool_results": [OBS[0][1]],
        }
    ]
    return value


class DeviceEnv(FakeEnv):
    def call(self, name, args):
        super().call(name, args)
        return {"ok": True, "appliances": copy.deepcopy(DEVICES)}


class ApplianceAmbiguityTests(unittest.TestCase):
    def test_visible_current_and_historical_ambiguity(self):
        for sample, obs in ((ITEM, OBS), (historical(), [])):
            before = copy.deepcopy((ACTION, sample, obs))
            call, reason = clarify_appliance(ACTION, sample, obs)
            self.assertEqual(
                call,
                {
                    "name": "sys.ask_missing_info",
                    "arguments": {
                        "tool_name": "appliances.stop",
                        "params": ["appliance_id"],
                    },
                },
            )
            self.assertEqual(reason["candidates"], 2)
            self.assertEqual((ACTION, sample, obs), before)

    def test_room_id_and_distinguishing_words_abstain(self):
        for suffix in ("cửa trên", "sân sau", "device_a", "phòng giặt"):
            with self.subTest(suffix=suffix):
                self.assertEqual(
                    clarify_appliance(
                        ACTION, {**ITEM, "request": "Tắt máy giặt " + suffix}, OBS
                    ),
                    (ACTION, None),
                )

    def test_scope_negation_quotes_and_plural_abstain(self):
        for request in (
            "Tắt hai máy giặt",
            "Tắt cả hai máy giặt",
            "Tắt hết máy giặt",
            "Tắt máy giặt nào cũng được",
            "Đừng tắt máy giặt",
            "Tắt máy giặt và máy sấy",
            'Gửi "tắt máy giặt"',
            "Tắt bất kỳ máy giặt",
        ):
            with self.subTest(request=request):
                self.assertEqual(
                    clarify_appliance(ACTION, {**ITEM, "request": request}, OBS),
                    (ACTION, None),
                )

    def test_generic_single_device_and_unrelated_negative_word(self):
        call, _ = clarify_appliance(
            ACTION, {**ITEM, "request": "Tôi không nghe gì hết, tắt bớt một cái"}, OBS
        )
        self.assertEqual(call["name"], "sys.ask_missing_info")

    def test_single_prior_start_or_unique_history_cue_abstain(self):
        for history in (
            [{"role": "user", "text": "Tôi cho khăn vào máy giặt cửa ngang"}],
            [
                {
                    "role": "assistant",
                    "text": "",
                    "tool_calls": [
                        {
                            "name": "appliances.start_cycle",
                            "arguments": {"appliance_id": "device_a"},
                        }
                    ],
                    "tool_results": [{"ok": True, "item": DEVICES[0]}],
                }
            ],
        ):
            sample = historical()
            sample["history"] += history
            self.assertEqual(clarify_appliance(ACTION, sample, []), (ACTION, None))

    def test_actual_stop_updates_running_candidates(self):
        stopped = copy.deepcopy(DEVICES[1])
        stopped["state"]["status"] = "idle"
        obs = [
            *OBS,
            (
                {"name": "appliances.stop", "arguments": {"appliance_id": "device_b"}},
                {"ok": True, "item": stopped},
            ),
        ]
        self.assertEqual(clarify_appliance(ACTION, ITEM, obs), (ACTION, None))

    def test_missing_failed_duplicate_and_single_evidence_abstain(self):
        for obs in (
            [],
            [(LIST, {"ok": False})],
            [(LIST, {"ok": True, "appliances": [DEVICES[0]]})],
            [(LIST, {"ok": True, "appliances": [DEVICES[0], DEVICES[0]]})],
            [(LIST, {"ok": True, "appliances": [{"id": "device_a"}, DEVICES[1]]})],
        ):
            self.assertEqual(clarify_appliance(ACTION, ITEM, obs), (ACTION, None))
        sample = historical()
        sample["history"][0]["tool_results"] = []
        self.assertEqual(clarify_appliance(ACTION, sample, []), (ACTION, None))

    def test_controller_executes_clarification_and_records_actual_call(self):
        env = DeviceEnv()
        backend = NativeBackend(
            [xml("appliances.list"), xml("appliances.stop", appliance_id="device_a")]
        )
        sample = copy.deepcopy(ITEM)
        sample["label"] = {"secret": "FORBIDDEN"}
        pred, trace = run_agent(
            sample, CATALOG, env, backend, appliance_ambiguity_guard=True
        )
        self.assertEqual(
            [c["name"] for c in pred["tool_calls"]],
            ["appliances.list", "sys.ask_missing_info"],
        )
        self.assertEqual(pred["tool_calls"], env.get_tool_calls())
        self.assertEqual(trace["stop_reason"], "ask_missing_info")
        self.assertNotIn("FORBIDDEN", str(backend.messages))
        self.assertEqual(len(backend.messages), 2)

    def test_disabled_guard_preserves_model_call(self):
        env = DeviceEnv()
        backend = NativeBackend(
            [
                xml("appliances.list"),
                xml("appliances.stop", appliance_id="device_a"),
                "",
            ]
        )
        pred, _ = run_agent(ITEM, CATALOG, env, backend)
        self.assertEqual(pred["tool_calls"][-1], ACTION)

    def test_non_native_rejects_flag(self):
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                DeviceEnv(),
                NativeBackend([]),
                appliance_ambiguity_guard=True,
            )

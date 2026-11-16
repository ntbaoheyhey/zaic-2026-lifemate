"""Artificial public API fixtures; never construct an official real-slot ToolEnv."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_effect_pilot as pilot


class ArtificialEnv:
    """Deliberately returns aliased records, like an in-memory simulator can."""

    def __init__(self, tool, record, mode=None, members=None):
        self.tool = tool
        self.record = copy.deepcopy(record)
        self.calls = []
        self.mode = mode
        self.members = members or ["Lan", "Minh"]

    def validate(self, name, arguments):
        return {"ok": True}

    def get_tool_calls(self):
        return self.calls

    def get_state_hash(self):
        return pilot.rank(pilot.canonical(self.record))

    def call(self, name, arguments):
        self.calls.append({"name": name, "arguments": copy.deepcopy(arguments)})
        _, read, collection, _ref = pilot.FAMILIES[self.tool]
        if name == read:
            return {"ok": True, collection: [self.record], "members": self.members}
        if self.mode != "noop":
            if self.tool == "smart_home.light_set":
                self.record["state"]["power"] = arguments["power"]
            elif self.tool == "door_lock.set_lock":
                self.record["locked"] = arguments["locked"]
            elif self.tool == "household_chores.assign":
                self.record["assignee"] = arguments["assignee"]
            else:
                self.record["status"] = "cancelled"
        if self.mode == "wrong_id":
            self.record["id"] = "different-record"
        if self.mode == "unrelated":
            self.record["name"] = "Changed unrelated name"
        if self.mode == "extra":
            self.calls.append({"name": name, "arguments": arguments})
        if self.mode == "missing_read":
            self.calls.pop(0)
        return {"ok": True, "done": self.mode != "done_false", "item": self.record}


class EffectPilotTests(unittest.TestCase):
    def fixture(self, tool="door_lock.set_lock", record=None, mode=None):
        if record is None:
            record = {
                "id": "lock_Z",
                "name": 'Cửa "phòng ngủ"',
                "locked": True,
                "battery": 80,
            }
        slot = {
            "slot_id": "t024-fixture",
            "source_id": "fixture",
            "candidate_key": "a" * 64,
            "tool": tool,
            "target_id": record["id"],
            "archived_name": record["name"],
            "archived_type": record.get("type"),
        }
        read = pilot.FAMILIES[tool][1]
        context = {
            "installed_apps": {tool.split(".")[0]: {"tools": [read, tool]}},
            "current_time": "2026-10-01",
        }
        return slot, context, ArtificialEnv(tool, record, mode=mode)

    def execute(self, tool="door_lock.set_lock", record=None, mode=None):
        slot, context, env = self.fixture(tool, record, mode)
        factory, seal = Mock(return_value=env), Mock()
        row = pilot.execute_slot(slot, context, factory, seal)
        factory.assert_called_once_with("fixture")
        return row, seal, env

    def test_cpu2_exact_independent_lock_and_light_effects(self):
        row, seal, _ = self.execute()
        self.assertTrue(row["ok"], row)
        self.assertEqual(
            row["write_result"]["item"],
            {"id": "lock_Z", "name": 'Cửa "phòng ngủ"', "locked": False, "battery": 80},
        )
        self.assertEqual(
            row["actual_calls"],
            [
                {"name": "door_lock.list_locks", "arguments": {}},
                {
                    "name": "door_lock.set_lock",
                    "arguments": {"lock_id": "lock_Z", "locked": False},
                },
            ],
        )
        self.assertEqual(
            row["sealed"]["task"]["request"],
            'Đọc danh sách khóa rồi mở khóa đúng một cửa có tên chính xác là "Cửa \\"phòng ngủ\\"". Chỉ thay đổi trạng thái khóa của cửa đó.',
        )
        seal.assert_called_once()
        row, _, _ = self.execute(
            "smart_home.light_set",
            {
                "id": "lamp_Z",
                "name": "Đèn bàn",
                "type": "light",
                "state": {"power": "off", "brightness": 17, "color": "warm"},
            },
        )
        self.assertTrue(row["ok"], row)
        self.assertEqual(
            row["write_result"]["item"]["state"],
            {"power": "on", "brightness": 17, "color": "warm"},
        )
        self.assertEqual(row["sealed"]["task"]["history"], [])

    def test_chore_and_subscription_expected_state(self):
        row, _, _ = self.execute(
            "household_chores.assign",
            {"id": "chore_Z", "name": "Lau nhà", "assignee": "Lan", "done": False},
        )
        self.assertTrue(row["ok"], row)
        self.assertEqual(
            row["write_result"]["item"],
            {"id": "chore_Z", "name": "Lau nhà", "assignee": "Minh", "done": False},
        )
        self.assertIn('"Minh"', row["sealed"]["task"]["request"])
        row, _, _ = self.execute(
            "subscriptions.cancel",
            {"id": "sub_Z", "name": "Gói học", "status": "active", "price": 19000},
        )
        self.assertTrue(row["ok"], row)
        self.assertEqual(row["write_result"]["item"]["status"], "cancelled")

    def test_duplicate_name_no_id_match_and_wrong_archive_identity_rejected(self):
        slot, _, env = self.fixture()
        original = {"ok": True, "locks": [env.record]}
        for change, expected in [
            ("duplicate", "ambiguous_name"),
            ("no_match", "missing_or_duplicate_id"),
            ("archive", "archive_identity_changed"),
        ]:
            observation = copy.deepcopy(original)
            if change == "duplicate":
                observation["locks"].append(observation["locks"][0] | {"id": "another"})
            elif change == "no_match":
                observation["locks"][0]["id"] = "another"
            else:
                observation["locks"][0]["name"] = "Other name"
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, expected),
            ):
                pilot.build_spec(slot, observation)

    def test_actual_call_and_effect_adversaries(self):
        for mode, reason in [
            ("wrong_id", "wrong_returned_effect"),
            ("extra", "actual_call_log"),
            ("missing_read", "actual_call_log"),
            ("done_false", "write_not_done"),
            ("noop", "state_noop"),
            ("unrelated", "wrong_returned_effect"),
        ]:
            with self.subTest(mode=mode):
                row, _, _ = self.execute(mode=mode)
                self.assertFalse(row["ok"])
                self.assertEqual(row["failure"]["reason"], reason)

    def test_observation_alias_is_copied_and_mutated_evidence_rejected(self):
        row, _, env = self.execute()
        self.assertTrue(row["ok"])
        self.assertTrue(row["read_result"]["locks"][0]["locked"])
        self.assertFalse(env.record["locked"])
        observation = copy.deepcopy(row["read_result"])
        observation["locks"][0]["locked"] = False
        with self.assertRaisesRegex(ValueError, "observation_mutated"):
            pilot.verify_execution(
                pilot.canonical(row["sealed"]["spec"]),
                observation,
                row["write_result"],
                row["actual_calls"],
                [
                    row[k]
                    for k in ("hash_before", "hash_after_read", "hash_after_write")
                ],
            )

    def test_spec_is_sealed_before_write_and_seal_failure_prevents_write(self):
        slot, context, env = self.fixture()
        seals = []

        def seal(value):
            self.assertEqual(len(env.calls), 1)
            self.assertTrue(env.record["locked"])
            seals.append(copy.deepcopy(value))

        row = pilot.execute_slot(slot, context, lambda sid: env, seal)
        self.assertTrue(row["ok"])
        self.assertEqual(seals[0], row["sealed"])
        self.assertEqual(
            seals[0]["spec_sha256"], pilot.rank(pilot.canonical(seals[0]["spec"]))
        )
        slot, context, env = self.fixture()
        row = pilot.execute_slot(
            slot, context, lambda sid: env, Mock(side_effect=OSError("seal failed"))
        )
        self.assertFalse(row["ok"])
        self.assertEqual(len(row["actual_calls"]), 1)

    def test_noop_initial_subscription_and_missing_member_fail_without_write(self):
        row, seal, _ = self.execute(
            "subscriptions.cancel",
            {"id": "sub_Z", "name": "Gói học", "status": "cancelled"},
        )
        self.assertEqual(row["failure"]["reason"], "subscription_not_active")
        self.assertEqual(len(row["actual_calls"]), 1)
        seal.assert_not_called()
        slot, context, env = self.fixture(
            "household_chores.assign",
            {"id": "chore_Z", "name": "Lau nhà", "assignee": "Lan", "done": False},
        )
        env.members = ["Lan", "", None]
        row = pilot.execute_slot(slot, context, lambda sid: env, Mock())
        self.assertEqual(row["failure"]["reason"], "no_different_member")

    def test_literal_bool_and_expected_item_type_are_enforced(self):
        row, _, _ = self.execute(record={"id": "lock_Z", "name": "Cửa", "locked": 1})
        self.assertEqual(row["failure"]["reason"], "invalid_locked")
        row, _, _ = self.execute()
        for wrong_effect in (0, True):
            wrong = copy.deepcopy(row["write_result"])
            wrong["item"]["locked"] = wrong_effect
            with (
                self.subTest(effect=wrong_effect),
                self.assertRaisesRegex(ValueError, "wrong_returned_effect"),
            ):
                pilot.verify_execution(
                    pilot.canonical(row["sealed"]["spec"]),
                    row["read_result"],
                    wrong,
                    row["actual_calls"],
                    [
                        row[k]
                        for k in ("hash_before", "hash_after_read", "hash_after_write")
                    ],
                )

    def test_unrelated_spec_mutation_and_impure_read_rejected(self):
        row, _, _ = self.execute()
        spec = copy.deepcopy(row["sealed"]["spec"])
        spec["expected"]["battery"] = 1
        with self.assertRaisesRegex(ValueError, "spec_unrelated_change"):
            pilot.verify_execution(
                pilot.canonical(spec),
                row["read_result"],
                row["write_result"],
                row["actual_calls"],
                [
                    row[k]
                    for k in ("hash_before", "hash_after_read", "hash_after_write")
                ],
            )
        with self.assertRaisesRegex(ValueError, "read_changed_state"):
            pilot.verify_execution(
                pilot.canonical(row["sealed"]["spec"]),
                row["read_result"],
                row["write_result"],
                row["actual_calls"],
                ["before", "changed", "after"],
            )

    def test_artifact_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sealed.json"
            pilot.write_new(path, {"a": 1})
            with self.assertRaises(FileExistsError):
                pilot.write_new(path, {"a": 2})
            self.assertEqual(json.loads(path.read_text()), {"a": 1})


if __name__ == "__main__":
    unittest.main()

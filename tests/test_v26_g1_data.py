import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from v26_g1_data import checked_variant, with_date_table


class G1DataTest(unittest.TestCase):
    def fixture(self, *, reject_empty=False, wrong_id=False):
        search = {"name": "contacts.search", "arguments": {"query": "Noisy Name"}}
        write = {"name": "contacts.use", "arguments": {"contact_id": "c1"}}
        row = {
            "id": "train_fixture",
            "label": {
                "tool_calls": [search, write],
                "final_state": {"app": {"saved": True}},
            },
        }

        class Env:
            def __init__(self):
                self.state = {"app": {"saved": False}, "untouched": 7}
                self.calls = []

            def get_state(self):
                return self.state

            def get_tool_calls(self):
                return self.calls

            def validate(self, name, args):
                return {
                    "ok": not (
                        reject_empty
                        and name == "contacts.search"
                        and args["query"] == ""
                    )
                }

            def call(self, name, args):
                self.calls.append({"name": name, "arguments": copy.deepcopy(args)})
                if name == "contacts.search":
                    return {
                        "ok": True,
                        "contacts": []
                        if args["query"]
                        else [{"id": "c2" if wrong_id else "c1"}],
                    }
                self.state["app"]["saved"] = True
                return {"ok": True}

        env = Env()
        catalog = {
            name: {"name": name, "description": "fixture", "parameters": {}}
            for name in ("contacts.search", "contacts.use")
        }
        controller = SimpleNamespace(
            empty_read_result=lambda result: result.get("contacts") == [],
            recovery_candidates=lambda *args: [
                {"action": {"name": "contacts.search", "arguments": {"query": ""}}}
            ],
        )
        item = {"context": {"installed_apps": {"contacts": {"tools": list(catalog)}}}}
        return row, env, catalog, controller, item, search

    def test_recovery_is_executed_before_gold_write_and_state_is_verified(self):
        row, env, catalog, controller, item, search = self.fixture()
        with patch("v26_g1_data.make_input", return_value=item):
            value = checked_variant(
                row, catalog, lambda _: env, controller, 0, search, ["c1"], recover=True
            )
        self.assertEqual(
            [c["name"] for c in env.calls],
            ["contacts.search", "contacts.search", "contacts.use"],
        )
        self.assertTrue(value["steps"][1]["recovery"])
        receipt = value["state_receipt"]
        self.assertEqual(
            receipt["actual_final_sha256"], receipt["expected_final_sha256"]
        )

    def test_schema_rejection_and_missing_gold_id_never_reach_write(self):
        for option, expected in [
            ("reject_empty", "kit_schema_rejected"),
            ("wrong_id", "gold_choice"),
        ]:
            row, env, catalog, controller, item, search = self.fixture(**{option: True})
            with (
                patch("v26_g1_data.make_input", return_value=item),
                self.assertRaisesRegex(ValueError, expected),
            ):
                checked_variant(
                    row,
                    catalog,
                    lambda _, current_env=env: current_env,
                    controller,
                    0,
                    search,
                    ["c1"],
                    recover=True,
                )
            self.assertFalse(env.state["app"]["saved"])

    def test_date_block_is_exact_and_cannot_be_added_twice(self):
        row = {
            "messages": [
                {
                    "role": "system",
                    "content": 'Policy\nCURRENT CONTEXT:\n{"current_time":"visible"}',
                }
            ]
        }
        controller = SimpleNamespace(
            render_date_table=lambda item: (
                "\nBẢNG NGÀY\n" + item["context"]["current_time"]
            )
        )
        value = with_date_table(row, controller)
        self.assertEqual(
            value["messages"][0]["content"],
            row["messages"][0]["content"] + "\nBẢNG NGÀY\nvisible",
        )
        self.assertNotIn("date_table_applied", row)
        with self.assertRaisesRegex(ValueError, "placement"):
            with_date_table(value, controller)


if __name__ == "__main__":
    unittest.main()

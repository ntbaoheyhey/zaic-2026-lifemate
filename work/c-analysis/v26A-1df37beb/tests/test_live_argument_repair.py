import copy
import json
import unittest
from pathlib import Path

import test_gates_v4
from test_baseline import FakeEnv
from test_native_agent import NativeBackend, xml

from lifemate.argument_repair import repair_call
from lifemate.native_agent import run_agent

RULES = json.loads(Path("research/lifemate/v8-r34-rules.json").read_text())
CATALOG = {
    "contacts.search": {
        "name": "contacts.search",
        "app": "contacts",
        "kind": "read",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}},
    },
    "sys.ask_missing_info": {
        "name": "sys.ask_missing_info",
        "parameters": {"properties": {}},
    },
}
ITEM = {
    "request": "Tìm liên hệ",
    "context": {"installed_apps": {"contacts": {"tools": ["contacts.search"]}}},
    "history": [],
}


class ContactEnv(FakeEnv):
    def __init__(self, names):
        super().__init__()
        self.names = names
        self.reads = 0

    def get_state(self):
        self.reads += 1
        return {"contacts": {"contacts": [{"name": n} for n in self.names]}}

    def call(self, name, args):
        result = super().call(name, args)
        self.names[:] = ["Unrelated replacement"]
        return result


class LiveArgumentRepairTests(unittest.TestCase):
    def test_repairs_before_execution_and_deduplicates_corrected_actual_calls(self):
        env = ContactEnv(["Nguyễn Văn An", "Nguyễn Văn Bình"])
        backend = NativeBackend(
            [
                xml("contacts.search", query="nguyen van an"),
                xml("contacts.search", query="nguyen van binh"),
                xml("contacts.search", query="Nguyễn Văn An"),
                "Finished.",
            ]
        )
        prediction, trace = run_agent(
            ITEM,
            CATALOG,
            env,
            backend,
            argument_repair_rules=RULES,
            block_repeated_calls=True,
        )
        self.assertEqual(env.reads, 1)
        self.assertEqual(
            [c["arguments"]["query"] for c in env.calls],
            ["Nguyễn Văn An", "Nguyễn Văn Bình"],
        )
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertNotIn("Unrelated replacement", str(backend.messages))
        self.assertFalse(trace.get("execution_error", False))

    def test_default_does_not_inspect_state_and_next_sample_has_fresh_names(self):
        env = FakeEnv()
        prediction, _ = run_agent(
            ITEM,
            CATALOG,
            env,
            NativeBackend([xml("contacts.search", query="nguyen van an"), "Finished."]),
        )
        self.assertEqual(
            prediction["tool_calls"][0]["arguments"]["query"], "nguyen van an"
        )
        for name in ("Nguyễn Văn An", "Nguyễn Văn Án"):
            env = ContactEnv([name])
            prediction, _ = run_agent(
                ITEM,
                CATALOG,
                env,
                NativeBackend(
                    [xml("contacts.search", query="nguyen van an"), "Finished."]
                ),
                argument_repair_rules=RULES,
            )
            self.assertEqual(prediction["tool_calls"][0]["arguments"]["query"], name)
            self.assertEqual(env.reads, 1)

    def test_cli_opt_in_and_schema_bound_numeric_repair(self):
        self.assertIsNone(
            test_gates_v4.V4CliTests().parse_infer([]).repair_env_arguments
        )
        self.assertEqual(
            test_gates_v4.V4CliTests()
            .parse_infer(
                [
                    "--repair-env-arguments",
                    "rules.json",
                ]
            )
            .repair_env_arguments,
            "rules.json",
        )
        call = {"name": "app.set", "arguments": {"quantity": "hai mươi", "id": "0012"}}
        catalog = {
            "app.set": {
                "parameters": {
                    "type": "object",
                    "properties": {
                        "quantity": {"type": "integer"},
                        "id": {"type": "string"},
                    },
                }
            }
        }
        original = copy.deepcopy(call)
        repaired = repair_call(call, catalog, {}, RULES, enabled=True)
        self.assertEqual(repaired["arguments"], {"quantity": 20, "id": "0012"})
        self.assertEqual(call, original)


if __name__ == "__main__":
    unittest.main()

import copy
import sys
import unittest
from pathlib import Path
from typing import ClassVar

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from diagnostic_empty_recheck_v10 import eligible
from diagnostic_groups_v10 import extra_removals
from diagnostic_oracles_v10 import OracleBackend, xml_call

from lifemate.native_agent import parse_native_plan


class Backend:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def complete(self, messages, tools, **kwargs):
        self.calls.append((copy.deepcopy(messages), tools))
        return self.reply


class Env:
    def __init__(self, calls=None):
        self.calls = calls or []

    def get_tool_calls(self):
        return self.calls


class OracleBoundaryTests(unittest.TestCase):
    catalog: ClassVar[dict] = {
        "x": {
            "parameters": {
                "type": "object",
                "properties": {"value": {"type": "integer"}},
            }
        },
        "y": {
            "parameters": {
                "type": "object",
                "properties": {"value": {"type": "integer"}},
            }
        },
    }

    def test_sequence_preserves_generated_argument_and_real_env_log(self):
        base = Backend(xml_call("y", {"value": 17}))
        env = Env()
        oracle = OracleBackend(base, ["x"], "sequence", env, self.catalog)
        messages = [{"role": "system", "content": "input"}]
        reply = oracle.complete(messages, tools=[])
        self.assertEqual(
            parse_native_plan(reply, self.catalog)[0],
            [{"name": "x", "arguments": {"value": 17}}],
        )
        self.assertEqual(env.calls, [])
        self.assertEqual(messages[0]["content"], "input")
        self.assertEqual(oracle.interventions[0]["model_name"], "y")

    def test_no_argument_proposal_cannot_become_an_empty_successful_call(self):
        oracle = OracleBackend(
            Backend("Đã xong"), ["x"], "sequence", Env(), self.catalog
        )
        reply = oracle.complete([{"role": "system", "content": "input"}], tools=[])
        with self.assertRaises(ValueError):
            parse_native_plan(reply, self.catalog)
        self.assertIn("parse_error", oracle.interventions[0])

    def test_name_set_oracle_rejects_a_hallucinated_tool(self):
        oracle = OracleBackend(
            Backend(xml_call("y", {"value": 1})), ["x"], "names", Env(), self.catalog
        )
        reply = oracle.complete([{"role": "system", "content": "input"}], tools=[])
        with self.assertRaises(ValueError):
            parse_native_plan(reply, self.catalog)
        self.assertIn("outside", oracle.interventions[0]["parse_error"])

    def test_completed_sequence_does_not_generate_or_execute_more(self):
        base = Backend("unused")
        env = Env([{"name": "x", "arguments": {"value": 3}}])
        oracle = OracleBackend(base, ["x"], "sequence", env, self.catalog)
        self.assertEqual(oracle.complete([], tools=[]), "Đã hoàn tất.")
        self.assertEqual(base.calls, [])
        self.assertEqual(len(env.calls), 1)

    def test_name_oracle_has_no_order_or_count_in_hint(self):
        base = Backend("text")
        oracle = OracleBackend(base, ["y", "x", "y"], "names", Env(), self.catalog)
        oracle.complete(
            [{"role": "system", "content": "input"}],
            tools=[{"function": {"name": n}} for n in ["x", "y", "z"]],
        )
        messages, tools = base.calls[0]
        self.assertIn('["x", "y"]', messages[0]["content"])
        self.assertEqual([t["function"]["name"] for t in tools], ["x", "y"])

    def test_removal_oracle_cannot_add_change_or_reorder_calls(self):
        p = [
            {"name": "x", "arguments": {"value": 1}},
            {"name": "y", "arguments": {}},
            {"name": "x", "arguments": {"value": 2}},
        ]
        variants = list(extra_removals(p, [{"name": "x"}, {"name": "y"}]))
        self.assertEqual(variants, [[p[0], p[1]], [p[1], p[2]]])

    def test_empty_selection_is_initial_final_text_only(self):
        self.assertTrue(eligible({"trace": [{"step": 0, "final_text": True}]}))
        self.assertFalse(eligible({"trace": [{"step": 1, "final_text": True}]}))
        self.assertFalse(eligible({"trace": [{"step": 0, "validation_error": "bad"}]}))


if __name__ == "__main__":
    unittest.main()

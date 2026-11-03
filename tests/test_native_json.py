import json
import unittest
from types import SimpleNamespace

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend

from lifemate.native_agent import native_protocol, parse_native_plan, run_agent


def call(name, arguments):
    return (
        "<tool_call>"
        + json.dumps({"name": name, "arguments": arguments})
        + "</tool_call>"
    )


class NativeJSONTests(unittest.TestCase):
    def test_protocol_is_selected_from_template_and_xml_remains_default(self):
        self.assertEqual(native_protocol("<tool_call><function=x><parameter=y>"), "xml")
        self.assertEqual(
            native_protocol('<tool_call>{"name": "x", "arguments": {}}</tool_call>'),
            "json",
        )
        with self.assertRaises(ValueError):
            native_protocol("unverified")
        with self.assertRaises(ValueError):
            parse_native_plan(call("light.list", {}), CATALOG)

    def test_json_roundtrip_handles_delimiter_in_string_and_rejects_malformed_blocks(
        self,
    ):
        action = {
            "name": "synthetic.echo",
            "arguments": {"text": "literal </tool_call> in data", "n": 3, "ok": True},
        }
        text = "Preamble\n" + call(action["name"], action["arguments"])
        actions, preamble = parse_native_plan(text, {}, protocol="json")
        self.assertEqual(actions, [action])
        self.assertEqual(preamble, "Preamble")
        for bad in [
            '<tool_call>{"name":"x","name":"y","arguments":{}}</tool_call>',
            '<tool_call>{"name":"x","arguments":{"n":NaN}}</tool_call>',
            '<tool_call>{"name":"x","arguments":{},"done":true}</tool_call>',
            '<tool_call>{"name":"x","arguments":[]}</tool_call>',
            call("x", {}) + "suffix",
            "```json\n" + call("x", {}) + "\n```",
            call("x", {}).removesuffix("</tool_call>"),
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_native_plan(bad, {}, protocol="json")

    def test_json_native_uses_same_environment_and_repeated_call_guard(self):
        backend = NativeBackend(
            [call("light.list", {}), call("light.list", {}), "Done"]
        )
        backend.tokenizer = SimpleNamespace(
            chat_template='<tool_call>{"name": "x", "arguments": {}}</tool_call>'
        )
        env = FakeEnv()
        prediction, trace = run_agent(
            item(), CATALOG, env, backend, block_repeated_calls=True
        )
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(trace["executed_call_count"], 1)


if __name__ == "__main__":
    unittest.main()

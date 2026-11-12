import copy
import json
import unittest
from types import SimpleNamespace

from submission_entrypoint import runtime_config
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend

from lifemate.native_agent import run_agent
from lifemate.rationale import separate_rationale


def call(name, **arguments):
    return (
        "<tool_call>"
        + json.dumps({"name": name, "arguments": arguments})
        + "</tool_call>"
    )


class RationaleRuntimeTests(unittest.TestCase):
    def backend(self, replies):
        backend = NativeBackend(replies)
        backend.tokenizer = SimpleNamespace(
            chat_template='<tool_call> "name" "arguments"'
        )
        return backend

    def test_only_calls_after_reasoning_execute_and_reasoning_remains_context(self):
        reason = (
            "<think>Example that must not execute: "
            + call("light.set", id="l1", power="on")
            + "</think>"
        )
        reply = reason + "\n" + call("light.list")
        backend = self.backend([reply, "<think>Không còn việc cần làm.</think>"])
        pred, trace = run_agent(
            item(), copy.deepcopy(CATALOG), FakeEnv(), backend, rationale=True
        )
        self.assertEqual([c["name"] for c in pred["tool_calls"]], ["light.list"])
        self.assertEqual(pred["state_hash"], "off")
        self.assertEqual(trace["trace"][0]["model_output"], reply)
        self.assertTrue(any(m.get("content") == reason for m in backend.messages[1]))

    def test_incomplete_reasoning_never_exposes_a_call(self):
        backend = self.backend(
            ["<think>" + call("light.set", id="l1", power="on"), "Done"]
        )
        pred, trace = run_agent(
            item(), copy.deepcopy(CATALOG), FakeEnv(), backend, rationale=True
        )
        self.assertFalse(pred["tool_calls"])
        self.assertIn("Incomplete rationale", trace["trace"][0]["validation_error"])

    def test_plain_outputs_and_literal_tag_arguments_are_preserved(self):
        output = call("light.set", id="<think>literal</think>", power="off")
        self.assertEqual(separate_rationale(output), (output, ""))
        self.assertEqual(
            separate_rationale("<think>Done.</think>"), ("", "<think>Done.</think>")
        )

    def test_packaged_configuration_routes_flag_without_increasing_token_budget(self):
        config = runtime_config(
            {"rationale": True, "timeout": 50}, measurement_budget=True
        )
        self.assertTrue(config["rationale"])
        self.assertEqual(config["max_tokens"], 256)
        self.assertFalse(runtime_config({})["rationale"])
        for config in (
            {"rationale": "true"},
            {"rationale": True, "controller": "baseline"},
        ):
            with self.assertRaises(ValueError):
                runtime_config(config)


if __name__ == "__main__":
    unittest.main()

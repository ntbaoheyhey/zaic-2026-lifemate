import copy
import json
import unittest
from unittest.mock import patch

from test_baseline import CATALOG, FakeEnv, ScriptedBackend, item

from lifemate.agent import parse_plan, run_agent


def call(name="light.set", **args):
    return {"name": name, "arguments": args}


class ProposalTests(unittest.TestCase):
    def setUp(self):
        self.catalog = copy.deepcopy(CATALOG)
        self.catalog["light.list"]["kind"] = "read"
        self.catalog["light.set"]["kind"] = "write"

    def test_json_lines_array_wrapper_and_tags(self):
        calls = [call(id="l1", power="off"), call(id="l2", power="off"), {"done": True}]
        forms = [
            "\n".join(json.dumps(x) for x in calls),
            json.dumps(calls),
            json.dumps({"tool_calls": calls}),
            "".join("<tool_call>" + json.dumps(x) + "</tool_call>" for x in calls),
        ]
        for text in forms:
            with self.subTest(text=text):
                self.assertEqual(parse_plan(text), calls)
        special = call(
            "notes.create", content="Literal } and </tool_call> stay inside text."
        )
        self.assertEqual(
            parse_plan("<tool_call>" + json.dumps(special) + "</tool_call>"), [special]
        )

    def test_entire_proposal_must_parse_before_any_execution(self):
        for text in [
            json.dumps(call(id="l1")) + '\n{"name":',
            '{"done":true}\n' + json.dumps(call(id="l1")),
            "Historical note: " + json.dumps({"tool_calls": [call(id="l1")]}),
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_plan(text)
        env = FakeEnv()
        backend = ScriptedBackend(
            [json.dumps(call(id="l1")) + '\n{"name":', '{"done":true}']
        )
        pred, _ = run_agent(item(), self.catalog, env, backend)
        self.assertEqual(pred["tool_calls"], [])

    def test_independent_writes_execute_in_order_and_done_is_terminal(self):
        calls = [call(id="l1", power="on"), call(id="l2", power="off")]
        backend = ScriptedBackend(
            ["\n".join(map(json.dumps, [*calls, {"done": True}]))]
        )
        pred, trace = run_agent(item(), self.catalog, FakeEnv(), backend)
        self.assertEqual(pred["tool_calls"], calls)
        self.assertEqual(trace["stop_reason"], "done")
        self.assertEqual(len(backend.messages), 1)

    def test_read_is_observation_barrier_and_deferred_writes_not_in_history(self):
        read = call("light.list")
        write = call(id="l1", power="on")
        backend = ScriptedBackend(
            [json.dumps([read, write, {"done": True}]), '{"done":true}']
        )
        pred, trace = run_agent(item(), self.catalog, FakeEnv(), backend)
        self.assertEqual(pred["tool_calls"], [read])
        self.assertTrue(trace["trace"][0]["observation_barrier"])
        assistants = [
            m["content"] for m in backend.messages[1] if m["role"] == "assistant"
        ]
        self.assertNotIn("light.set", " ".join(assistants))
        self.assertEqual(json.loads(assistants[-1]), {"tool_calls": [read]})

    def test_partial_execution_is_retained_when_next_proposal_invalid(self):
        first = call(id="l1", power="on")
        backend = ScriptedBackend(
            [json.dumps([first, call(power="off"), call(id="l2")]), '{"done":true}']
        )
        pred, trace = run_agent(item(), self.catalog, FakeEnv(), backend)
        self.assertEqual(pred["tool_calls"], [first])
        self.assertIn("validation_error", trace["trace"][1])

    def test_noop_result_blocks_remaining_batch(self):
        class Noop(FakeEnv):
            def call(self, name, args):
                self.calls.append({"name": name, "arguments": args})
                return {"ok": True, "done": False, "message": "Not possible"}

        first = call(id="l1")
        backend = ScriptedBackend([json.dumps([first, call(id="l2")]), '{"done":true}'])
        pred, _ = run_agent(item(), self.catalog, Noop(), backend)
        self.assertEqual(pred["tool_calls"], [first])

    def test_call_budget_and_deadline_apply_inside_batch(self):
        calls = [call(id=f"l{i}", power="on") for i in range(4)]
        pred, trace = run_agent(
            item(),
            self.catalog,
            FakeEnv(),
            ScriptedBackend([json.dumps(calls)]),
            max_steps=2,
        )
        self.assertEqual(len(pred["tool_calls"]), 2)
        self.assertEqual(trace["stop_reason"], "max_calls")

        clock = [0.0]

        class SlowWrite(FakeEnv):
            def call(self, *args, **kwargs):
                result = super().call(*args, **kwargs)
                clock[0] += 0.01
                return result

        with patch("lifemate.agent.time.monotonic", side_effect=lambda: clock[0]):
            pred, trace = run_agent(
                item(),
                self.catalog,
                SlowWrite(),
                ScriptedBackend([json.dumps(calls)]),
                timeout=0.005,
            )
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertTrue(trace["timed_out"])

    def test_missing_info_stops_batch(self):
        ask = call("sys.ask_missing_info", tool_name="light.set", params=["id"])
        pred, trace = run_agent(
            item(),
            self.catalog,
            FakeEnv(),
            ScriptedBackend([json.dumps([ask, call(id="l1")])]),
        )
        self.assertEqual(pred["tool_calls"], [ask])
        self.assertEqual(trace["stop_reason"], "ask_missing_info")

    def test_prose_with_historical_calls_cannot_execute_them(self):
        text = "Already completed. Historical actions: " + json.dumps(
            {"tool_calls": [call(id="l1")]}
        )
        pred, trace = run_agent(
            item(), self.catalog, FakeEnv(), ScriptedBackend([text])
        )
        self.assertEqual(pred["tool_calls"], [])
        self.assertEqual(trace["stop_reason"], "final_text")


if __name__ == "__main__":
    unittest.main()

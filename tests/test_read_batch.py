import contextlib
import copy
import io
import sys
import unittest
from unittest.mock import patch

import test_gates_v4
from submission_entrypoint import runtime_config
from test_native_agent import NativeBackend, xml

from lifemate import cli
from lifemate.native_agent import run_agent
from lifemate.pipeline import run_sample


def fixture():
    catalog = {
        "demo.scan": {
            "name": "demo.scan",
            "kind": "read",
            "parameters": {
                "type": "object",
                "properties": {"group": {"type": "string"}},
                "required": ["group"],
            },
        },
        "demo.inspect": {
            "name": "demo.inspect",
            "kind": "read",
            "parameters": {
                "type": "object",
                "properties": {"id": {"type": "string", "x-ref": "demo.items"}},
                "required": ["id"],
            },
        },
        "demo.change": {
            "name": "demo.change",
            "kind": "write",
            "parameters": {"properties": {}},
        },
    }
    sample = {
        "request": "Read the requested groups.",
        "context": {"installed_apps": {"demo": {"tools": list(catalog)}}},
        "history": [],
    }
    return sample, catalog


class ReadEnv:
    def __init__(self, result=None):
        self.calls = []
        self.result = result or {"ok": True, "items": [{"id": "fresh-id"}]}

    def validate(self, name, args):
        return {"ok": True}

    def call(self, name, args):
        self.calls.append({"name": name, "arguments": copy.deepcopy(args)})
        return copy.deepcopy(self.result)

    def get_tool_calls(self):
        return copy.deepcopy(self.calls)

    def get_state_hash(self):
        return "synthetic-unchanged"

    def get_state(self):
        raise AssertionError("Hidden state is unavailable to the agent")


class ReadBatchTests(unittest.TestCase):
    def setUp(self):
        self.sample, self.catalog = fixture()
        self.first = xml("demo.scan", group="red")
        self.second = xml("demo.scan", group="blue")

    def run_case(self, replies, *, env=None, enabled=True, **kwargs):
        backend, env = NativeBackend(replies), env or ReadEnv()
        prediction, trace = run_agent(
            self.sample,
            self.catalog,
            env,
            backend,
            batch_grounded_reads=enabled,
            **kwargs,
        )
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        return prediction, trace, backend

    def test_six_grounded_reads_execute_in_order_before_one_observation_turn(self):
        proposals = [xml("demo.scan", group=f"group-{i}") for i in range(6)]
        prediction, trace, backend = self.run_case(["\n".join(proposals), "Done"])
        self.assertEqual(len(prediction["tool_calls"]), 6)
        self.assertEqual(len(backend.messages), 2)
        self.assertEqual(
            [c["arguments"]["group"] for c in prediction["tool_calls"]],
            [f"group-{i}" for i in range(6)],
        )
        self.assertEqual(
            sum(bool(e.get("read_batch_continued")) for e in trace["trace"]), 5
        )
        self.assertEqual(
            [m["role"] for m in backend.messages[1][-7:]],
            ["assistant", *(["tool"] * 6)],
        )
        self.assertEqual(len(backend.messages[1][-7]["tool_calls"]), 6)

    def test_default_still_replans_after_each_read(self):
        prediction, trace, backend = self.run_case(
            [self.first + self.second, self.second, "Done"], enabled=False
        )
        self.assertEqual(len(prediction["tool_calls"]), 2)
        self.assertEqual(len(backend.messages), 3)
        self.assertTrue(trace["trace"][0]["observation_barrier"])
        self.assertFalse(any(e.get("read_batch_continued") for e in trace["trace"]))

    def test_write_waits_for_observation_even_when_its_arguments_are_known(self):
        write = xml("demo.change")
        prediction, trace, backend = self.run_case(
            [self.first + self.second + write, write, "Done"]
        )
        self.assertEqual(
            [c["name"] for c in prediction["tool_calls"]],
            ["demo.scan", "demo.scan", "demo.change"],
        )
        self.assertEqual(len(backend.messages[1][-3]["tool_calls"]), 2)
        self.assertTrue(trace["trace"][1]["observation_barrier"])
        self.assertEqual(trace["trace"][1]["deferred_proposals"], 1)

    def test_newly_returned_id_cannot_ground_another_read_in_the_same_turn(self):
        dependent = xml("demo.inspect", id="fresh-id")
        prediction, trace, backend = self.run_case(
            [self.first + dependent, dependent, "Done"]
        )
        self.assertEqual(len(prediction["tool_calls"]), 2)
        self.assertEqual(len(backend.messages), 3)
        self.assertEqual(len(backend.messages[1][-2]["tool_calls"]), 1)
        self.assertTrue(trace["trace"][0]["observation_barrier"])
        self.assertFalse(any(e.get("validation_error") for e in trace["trace"]))

    def test_id_already_in_visible_input_can_be_used_in_read_batch(self):
        self.sample["request"] = "Read known-id from both sources."
        prediction, trace, backend = self.run_case(
            [self.first + xml("demo.inspect", id="known-id"), "Done"]
        )
        self.assertEqual(len(prediction["tool_calls"]), 2)
        self.assertEqual(len(backend.messages), 2)
        self.assertTrue(trace["trace"][0]["read_batch_continued"])

    def test_failed_or_incomplete_result_stops_batch_and_preserves_actual_call(self):
        for result in ({"ok": False}, {"ok": True, "done": False}, {"items": []}):
            with self.subTest(result=result):
                prediction, trace, _ = self.run_case(
                    [self.first + self.second, "Done"], env=ReadEnv(result)
                )
                self.assertEqual(len(prediction["tool_calls"]), 1)
                self.assertTrue(trace["trace"][0]["observation_barrier"])

    def test_missing_required_unavailable_or_untyped_read_is_deferred(self):
        for condition in ("required", "unavailable", "untyped"):
            with self.subTest(condition=condition):
                self.sample, self.catalog = fixture()
                other = xml("demo.inspect", id="known-id")
                self.sample["request"] += " known-id"
                if condition == "required":
                    other = xml("demo.inspect")
                elif condition == "unavailable":
                    self.sample["context"]["installed_apps"]["demo"]["tools"].remove(
                        "demo.inspect"
                    )
                else:
                    del self.catalog["demo.inspect"]["kind"]
                prediction, trace, _ = self.run_case([self.first + other, "Done"])
                self.assertEqual(len(prediction["tool_calls"]), 1)
                self.assertTrue(trace["trace"][0]["observation_barrier"])

    def test_call_budget_and_repeat_guard_remain_effective(self):
        prediction, trace, _ = self.run_case([self.first + self.second], max_calls=1)
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(trace["stop_reason"], "max_calls")
        prediction, trace, _ = self.run_case(
            [self.first + self.first, "Done"], block_repeated_calls=True
        )
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertTrue(trace["trace"][1]["repeated_call_blocked"])

    def test_deadline_after_a_read_stops_remaining_proposals(self):
        clock = [0.0]

        class SlowRead(ReadEnv):
            def call(self, *args):
                result = super().call(*args)
                clock[0] = 11.0
                return result

        with patch(
            "lifemate.native_agent.time.monotonic", side_effect=lambda: clock[0]
        ):
            prediction, trace, _ = self.run_case(
                [self.first + self.second], env=SlowRead(), timeout=10
            )
        self.assertTrue(trace["timed_out"])
        self.assertEqual(len(prediction["tool_calls"]), 1)

    def test_pipeline_forwards_flag_and_rejects_baseline(self):
        row = {
            "audio_text": self.sample["request"],
            "context": self.sample["context"],
            "history": [],
        }
        backend = NativeBackend([self.first + self.second, "Done"])
        prediction, trace, _ = run_sample(
            row,
            "train",
            ".",
            self.catalog,
            ReadEnv(),
            backend,
            controller="native",
            batch_grounded_reads=True,
        )
        self.assertEqual(len(prediction["tool_calls"]), 2)
        self.assertTrue(trace["trace"][0]["read_batch_continued"])
        with self.assertRaisesRegex(ValueError, "native only"):
            run_sample(
                row,
                "train",
                ".",
                self.catalog,
                ReadEnv(),
                backend,
                controller="baseline",
                batch_grounded_reads=True,
            )

    def test_cli_and_deployment_preserve_opt_in_flag(self):
        self.assertFalse(
            test_gates_v4.V4CliTests().parse_infer([]).batch_grounded_reads
        )
        self.assertTrue(
            test_gates_v4.V4CliTests()
            .parse_infer(["--batch-grounded-reads"])
            .batch_grounded_reads
        )
        self.assertFalse(runtime_config({})["batch_grounded_reads"])
        self.assertTrue(
            runtime_config({"batch_grounded_reads": True})["batch_grounded_reads"]
        )
        with self.assertRaises(ValueError):
            runtime_config({"controller": "baseline", "batch_grounded_reads": True})
        argv = [
            "lifemate",
            "infer",
            "--root",
            "unused",
            "--model",
            "models/test",
            "--output",
            "unused.jsonl",
            "--controller",
            "baseline",
            "--batch-grounded-reads",
        ]
        with (
            patch.object(sys, "argv", argv),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            cli.main()


if __name__ == "__main__":
    unittest.main()

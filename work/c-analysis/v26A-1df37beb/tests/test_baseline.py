import copy
import json
import random
import time
import unittest

from lifemate.agent import parse_action, run_agent
from lifemate.backends import MLXBackend
from lifemate.data import build_manifest, make_input
from lifemate.evaluate import (
    call_matches,
    evaluate_train,
    maximum_matches,
    score_calls,
    token_f1,
)

CATALOG = {
    "light.list": {
        "name": "light.list",
        "parameters": {"properties": {}},
        "description": "List lights",
    },
    "light.set": {
        "name": "light.set",
        "parameters": {
            "properties": {"id": {"type": "string"}, "power": {"type": "string"}}
        },
    },
    "sys.ask_missing_info": {
        "name": "sys.ask_missing_info",
        "parameters": {"properties": {"tool_name": {}, "params": {}}},
    },
}


class FakeEnv:
    def __init__(self):
        self.calls = []
        self.power = "off"

    def validate(self, name, args):
        if name == "light.set" and "id" not in args:
            return {"ok": False, "error": "Missing id"}
        return {"ok": True}

    def call(self, name, args):
        self.calls.append({"name": name, "arguments": copy.deepcopy(args)})
        if name == "light.set":
            self.power = args.get("power", self.power)
            return {"ok": True, "done": True}
        return {"ok": True, "devices": [{"id": "l1", "power": self.power}]}

    def get_tool_calls(self):
        return copy.deepcopy(self.calls)

    def get_state_hash(self):
        return self.power

    def get_state(self):
        raise AssertionError("Agent must not inspect hidden state")


class ScriptedBackend:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.messages = []

    def complete(self, messages, **kwargs):
        self.messages.append(copy.deepcopy(messages))
        return next(self.replies)


def item():
    return {
        "request": "Bật đèn",
        "context": {
            "installed_apps": {"light": {"tools": ["light.list", "light.set"]}}
        },
        "history": [],
    }


class AgentTests(unittest.TestCase):
    def test_native_single_call_wrapper_and_multiple_rejection(self):
        call = {"name": "light.list", "arguments": {}}
        self.assertEqual(parse_action(json.dumps({"tool_calls": [call]})), call)
        self.assertEqual(parse_action('{"name":"light.list","parameters":{}}'), call)
        with self.assertRaises(ValueError):
            parse_action('{"name":"light.list","parameters":{},"arguments":{}}')
        with self.assertRaises(ValueError):
            parse_action(json.dumps({"tool_calls": [call, call]}))

    def test_kv_reuse_requires_exact_prefix_and_new_input(self):
        self.assertEqual(MLXBackend.reusable_prefix([1, 2, 3], [1, 2]), 2)
        self.assertEqual(MLXBackend.reusable_prefix([1, 3, 2], [1, 2]), 0)
        self.assertEqual(MLXBackend.reusable_prefix([1, 2], [1, 2]), 0)
        self.assertEqual(MLXBackend.reusable_prefix([1], [1, 2]), 0)

    def test_read_then_write_uses_feedback_and_logs(self):
        backend = ScriptedBackend(
            [
                '{"name":"light.list","arguments":{}}',
                '{"name":"light.set","arguments":{"id":"l1","power":"on"}}',
                '{"done":true}',
            ]
        )
        env = FakeEnv()
        pred, trace = run_agent(item(), CATALOG, env, backend)
        self.assertEqual(len(pred["tool_calls"]), 2)
        self.assertEqual(pred["state_hash"], "on")
        self.assertEqual(trace["stop_reason"], "done")
        self.assertIn("l1", backend.messages[1][-1]["content"])

    def test_schema_repair_does_not_execute_invalid_call(self):
        backend = ScriptedBackend(
            [
                '{"name":"light.set","arguments":{"power":"on"}}',
                '{"name":"light.set","arguments":{"id":"l1","power":"on"}}',
                '{"done":true}',
            ]
        )
        env = FakeEnv()
        pred, trace = run_agent(item(), CATALOG, env, backend)
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertIn("validation_error", trace["trace"][0])

    def test_unavailable_tool_and_extra_args_never_execute(self):
        env = FakeEnv()
        backend = ScriptedBackend(
            [
                '{"name":"bank.send","arguments":{}}',
                '{"name":"light.list","arguments":{"hidden":"x"}}',
                '{"done":true}',
            ]
        )
        pred, _ = run_agent(item(), CATALOG, env, backend)
        self.assertEqual(pred["tool_calls"], [])

    def test_history_is_not_replayed(self):
        x = item()
        x["history"] = [
            {
                "role": "assistant",
                "tool_calls": [
                    {"name": "light.set", "arguments": {"id": "l1", "power": "on"}}
                ],
            }
        ]
        pred, _ = run_agent(x, CATALOG, FakeEnv(), ScriptedBackend(['{"done":true}']))
        self.assertEqual(pred["tool_calls"], [])

    def test_late_generation_cannot_write(self):
        class Slow:
            def complete(self, *args, **kwargs):
                time.sleep(0.01)
                return '{"name":"light.set","arguments":{"id":"l1","power":"on"}}'

        pred, trace = run_agent(item(), CATALOG, FakeEnv(), Slow(), timeout=0.001)
        self.assertEqual(pred["tool_calls"], [])
        self.assertTrue(trace["timed_out"])

    def test_parse_rejects_multiple_actions_and_boolean_impersonation(self):
        for text in [
            "{} {}",
            "[]",
            '{"done":1}',
            '{"done":true,"name":"x"}',
            '{"name":"x","arguments":[]}',
        ]:
            with self.subTest(text=text), self.assertRaises((ValueError, TypeError)):
                parse_action(text)
        self.assertEqual(parse_action('```json\n{"done":true}\n```'), {"done": True})


class DataTests(unittest.TestCase):
    def row(self):
        return {
            "id": "synthetic",
            "audio": "final.wav",
            "audio_text": "Bật đèn",
            "context": {
                "installed_apps": {
                    "light": {"tools": ["light.list"], "state": {"secret": "HIDDEN"}}
                }
            },
            "history": [
                {"role": "user", "audio": "before.wav", "audio_text": "Phòng khách"}
            ],
            "label": {"secret": "GOLD"},
        }

    def test_labels_and_state_are_not_model_input(self):
        result = make_input(self.row(), "train")
        encoded = json.dumps(result)
        self.assertNotIn("GOLD", encoded)
        self.assertNotIn("HIDDEN", encoded)
        self.assertNotIn("label", result)

    def test_public_gold_mode_rejected(self):
        with self.assertRaises(ValueError):
            make_input(self.row(), "public_test")

    def test_asr_must_cover_history_and_replaces_gold(self):
        with self.assertRaises(ValueError):
            make_input(self.row(), "train", {"final.wav": "prediction"})
        result = make_input(
            self.row(), "public_test", {"final.wav": "prediction", "before.wav": "past"}
        )
        self.assertEqual(result["request"], "prediction")
        self.assertEqual(result["history"][0]["text"], "past")

    def test_manifest_stable_disjoint_and_grouped(self):
        rows = []
        for i in range(40):
            r = self.row()
            r["id"] = str(i)
            r["audio_text"] = f"Question {i // 2}"
            r["label"] = {"tool_calls": [{"name": "light.list", "arguments": {}}]}
            rows.append(r)
        m = build_manifest(rows, "sha")
        random.Random(7).shuffle(rows)
        self.assertEqual(m, build_manifest(rows, "sha"))
        parts = m["partitions"]
        flat = [q for ids in parts.values() for q in ids]
        self.assertEqual(len(set(flat)), 40)
        self.assertEqual(len(flat), 40)
        location = {q: part for part, ids in parts.items() for q in ids}
        for i in range(0, 40, 2):
            self.assertEqual(location[str(i)], location[str(i + 1)])


class ScoreTests(unittest.TestCase):
    def test_replay_checks_hash_missing_rows_and_recorded_timeout(self):
        class EvaluationEnv(FakeEnv):
            def get_state(self):
                return {"light": {"power": self.power}}

        class Runtime:
            @staticmethod
            def ToolEnv(*args, **kwargs):
                return EvaluationEnv()

            @staticmethod
            def state_hash(state):
                return state["light"]["power"]

        call = {"name": "light.set", "arguments": {"id": "l1", "power": "on"}}
        rows = [
            {
                "id": str(i),
                "label": {
                    "tool_calls": [call],
                    "final_state": {"light": {"power": "on"}},
                },
            }
            for i in range(2)
        ]
        pred = [{"id": "0", "tool_calls": [call], "state_hash": "forged"}]
        result = evaluate_train(rows, pred, CATALOG, Runtime, ".")
        self.assertEqual(result["score"], 0)
        self.assertEqual(result["missing_predictions"], 1)
        pred[0]["state_hash"] = "on"
        result = evaluate_train(
            rows, pred, CATALOG, Runtime, ".", {"0": {"timed_out": True}}
        )
        self.assertEqual(result["score"], 50)
        self.assertEqual(result["score_with_recorded_timeouts"], 0)
        pred[0]["id"] = "unknown"
        with self.assertRaises(ValueError):
            evaluate_train(rows, pred, CATALOG, Runtime, ".")

    def call(self, text):
        return {"name": "note.write", "arguments": {"body": text}}

    def setUp(self):
        self.catalog = {
            "note.write": {"parameters": {"properties": {"body": {"x-match": "fuzzy"}}}}
        }

    def test_state_gate_and_extra_calls(self):
        gold = [self.call("one"), self.call("two"), self.call("three")]
        self.assertEqual(score_calls(gold, gold, self.catalog, False), 0)
        self.assertAlmostEqual(
            score_calls(gold + [self.call("extra")], gold, self.catalog, True), 6 / 7
        )

    def test_one_to_one_matching_can_reassign(self):
        pred = [self.call("a b"), self.call("a")]
        gold = [self.call("a"), self.call("a b c")]
        self.assertEqual(maximum_matches(pred, gold, self.catalog), 2)
        self.assertEqual(
            maximum_matches([gold[0], gold[0]], [gold[0]], self.catalog), 1
        )

    def test_fuzzy_threshold_is_strict_and_accents_preserved(self):
        self.assertEqual(token_f1("one two three four five", "one two three z q"), 0.6)
        self.assertFalse(
            call_matches(
                self.call("one two three four five"),
                self.call("one two three z q"),
                self.catalog,
            )
        )
        self.assertEqual(token_f1("a\u0301", "Á"), 1)
        self.assertEqual(token_f1("a", "á"), 0)

    def test_empty_gold_and_strict_non_fuzzy_types(self):
        self.assertEqual(score_calls([], [], self.catalog, True), 1)
        self.assertEqual(score_calls([self.call("x")], [], self.catalog, True), 0)
        self.assertFalse(
            call_matches(
                {"name": "x", "arguments": {"v": True}},
                {"name": "x", "arguments": {"v": 1}},
                {},
            )
        )


if __name__ == "__main__":
    unittest.main()

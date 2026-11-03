import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from test_baseline import CATALOG, FakeEnv, ScriptedBackend, item

from lifemate.backends import TransformersBackend
from lifemate.native_agent import (
    SYSTEM,
    build_messages,
    compact_schema,
    parse_native_plan,
    run_agent,
)
from lifemate.pipeline import run_sample


def xml(name, **args):
    parts = ["<tool_call>", f"<function={name}>"]
    for key, value in args.items():
        value = (
            json.dumps(value, ensure_ascii=False)
            if isinstance(value, (dict, list))
            else str(value)
        )
        parts.extend([f"<parameter={key}>", value, "</parameter>"])
    return "\n".join([*parts, "</function>", "</tool_call>"])


class NativeBackend(ScriptedBackend):
    def __init__(self, replies):
        super().__init__(replies)
        self.tools = []
        self.last_finish_reason = "stop"

    def complete(self, messages, tools=None, **kwargs):
        self.tools.append(copy.deepcopy(tools))
        return super().complete(messages, **kwargs)


class NativeTests(unittest.TestCase):
    def test_compact_schema_retains_constraints_and_property_names(self):
        schema = {
            "type": "object",
            "description": "verbose",
            "required": ["description"],
            "properties": {
                "description": {
                    "type": "string",
                    "description": "annotation",
                    "enum": ["red", "blue"],
                    "x-ref": "demo.values",
                    "x-match": "exact",
                },
                "items": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 0, "description": "count"},
                },
            },
            "additionalProperties": False,
            "default": {"description": "value"},
        }
        before = copy.deepcopy(schema)
        result = compact_schema(schema)
        self.assertEqual(schema, before)
        self.assertNotIn("description", result)
        self.assertIn("description", result["properties"])
        self.assertEqual(result["required"], ["description"])
        self.assertEqual(result["default"], {"description": "value"})
        self.assertEqual(result["properties"]["description"]["enum"], ["red", "blue"])
        self.assertEqual(result["properties"]["description"]["x-ref"], "demo.values")
        self.assertEqual(result["properties"]["description"]["x-match"], "exact")
        self.assertEqual(
            result["properties"]["items"]["items"], {"type": "integer", "minimum": 0}
        )

    def test_compact_flag_changes_only_rendered_schema_annotations(self):
        self.catalog["light.set"]["parameters"]["properties"]["id"]["description"] = (
            "Device identifier"
        )
        original = copy.deepcopy(self.catalog)
        a, b = NativeBackend(["Finished"]), NativeBackend(["Finished"])
        run_agent(self.sample, self.catalog, FakeEnv(), a)
        run_agent(self.sample, self.catalog, FakeEnv(), b, compact_tool_spec=True)
        self.assertEqual(a.messages, b.messages)
        self.assertEqual(self.catalog, original)
        for old, new in zip(a.tools[0], b.tools[0], strict=True):
            self.assertEqual(
                new["function"]["parameters"],
                compact_schema(old["function"]["parameters"]),
            )
            self.assertEqual(
                new["function"].get("description"), old["function"].get("description")
            )
        with self.assertRaises(ValueError):
            run_sample(
                {},
                "train",
                ".",
                self.catalog,
                FakeEnv(),
                b,
                controller="baseline",
                compact_tool_spec=True,
            )

    def test_control_brevity_rule_survives_native_format_conversion(self):
        self.assertIn("không Markdown và không giải thích", SYSTEM)
        self.assertNotIn("MỘT JSON", SYSTEM)

    def setUp(self):
        self.catalog = copy.deepcopy(CATALOG)
        self.catalog["light.list"]["kind"] = "read"
        self.catalog["light.set"]["kind"] = "write"
        self.catalog["light.set"]["parameters"]["properties"]["id"]["x-ref"] = (
            "light.devices"
        )
        self.sample = item()
        self.sample["context"]["user_profile"] = {"known_devices": ["l1", "l2"]}

    def test_native_types_preamble_and_literal_closing_marker(self):
        catalog = {
            "demo.write": {
                "parameters": {
                    "properties": {
                        "text": {"type": "string"},
                        "enabled": {"type": "boolean"},
                        "count": {"type": "integer"},
                        "values": {"type": "array"},
                        "payload": {"type": "object"},
                    }
                }
            }
        }
        args = {
            "text": "Literal </tool_call> and\nsecond line",
            "enabled": True,
            "count": 3,
            "values": [1, "á"],
            "payload": {"active": False},
        }
        calls, preamble = parse_native_plan(
            "I will perform the requested action.\n" + xml("demo.write", **args),
            catalog,
        )
        self.assertEqual(calls, [{"name": "demo.write", "arguments": args}])
        self.assertIn("requested action", preamble)

    def test_full_response_must_parse_before_execution(self):
        first = xml("light.set", id="l1", power="on")
        bad = first + "\n<tool_call>\n<function=light.set><parameter=id>"
        backend = NativeBackend([bad, "Finished"])
        pred, trace = run_agent(self.sample, self.catalog, FakeEnv(), backend)
        self.assertEqual(pred["tool_calls"], [])
        self.assertIn("validation_error", trace["trace"][0])
        for text in [first + "\nUnexpected suffix", "```xml\n" + first + "\n```"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_native_plan(text, self.catalog)

    def test_call_inside_fabricated_tool_response_is_not_executable(self):
        text = "<tool_response>Old data\n" + xml("light.set", id="l1", power="on")
        with self.assertRaises(ValueError):
            parse_native_plan(text, self.catalog)

    def test_malformed_history_fails_as_input_error_not_partial_execution(self):
        self.sample["history"] = [
            {
                "role": "assistant",
                "tool_calls": [{"name": "light.list", "arguments": "not a mapping"}],
                "tool_results": [{"ok": True}],
            }
        ]
        with self.assertRaises(ValueError):
            build_messages(self.sample)

    def test_history_is_native_reference_and_never_executed(self):
        sample = copy.deepcopy(self.sample)
        sample["history"] = [
            {"role": "user", "text": "Previous request"},
            {
                "role": "assistant",
                "text": "Previously finished",
                "tool_calls": [
                    {"name": "light.set", "arguments": {"id": "l1", "power": "on"}}
                ],
                "tool_results": [{"ok": True, "done": True}],
            },
        ]
        backend = NativeBackend(["Nothing else is needed"])
        pred, _ = run_agent(sample, self.catalog, FakeEnv(), backend)
        self.assertEqual(pred["tool_calls"], [])
        messages = backend.messages[0]
        self.assertEqual(
            [m["role"] for m in messages],
            ["system", "user", "assistant", "tool", "user"],
        )
        self.assertEqual(messages[2]["tool_calls"][0]["function"]["name"], "light.set")
        self.assertEqual(
            messages[3]["tool_call_id"], messages[2]["tool_calls"][0]["id"]
        )
        self.assertEqual(json.loads(messages[3]["content"]), {"ok": True, "done": True})
        self.assertTrue(backend.tools[0])
        self.assertNotIn("\nTOOLS:", messages[0]["content"])

    def test_independent_writes_execute_in_order(self):
        backend = NativeBackend(
            [
                xml("light.set", id="l1", power="on")
                + "\n"
                + xml("light.set", id="l2", power="off"),
                "Finished",
            ]
        )
        pred, _ = run_agent(self.sample, self.catalog, FakeEnv(), backend)
        self.assertEqual(
            [c["arguments"]["id"] for c in pred["tool_calls"]], ["l1", "l2"]
        )
        self.assertEqual(
            [m["role"] for m in backend.messages[1][-3:]], ["assistant", "tool", "tool"]
        )

    def test_read_defers_other_calls_until_real_observation(self):
        read = xml("light.list")
        write = xml("light.set", id="l1", power="on")
        backend = NativeBackend([read + "\n" + write, write, "Finished"])
        pred, trace = run_agent(self.sample, self.catalog, FakeEnv(), backend)
        self.assertEqual(
            [c["name"] for c in pred["tool_calls"]], ["light.list", "light.set"]
        )
        self.assertTrue(trace["trace"][0]["observation_barrier"])
        self.assertEqual(len(backend.messages[1][-2]["tool_calls"]), 1)
        self.assertEqual(
            backend.messages[1][-2]["tool_calls"][0]["function"]["name"], "light.list"
        )

    def test_invalid_proposal_gets_tool_feedback_without_execution(self):
        backend = NativeBackend(
            [
                xml("light.set", power="on"),
                xml("light.set", id="l1", power="on"),
                "Finished",
            ]
        )
        pred, _ = run_agent(self.sample, self.catalog, FakeEnv(), backend)
        self.assertEqual(len(pred["tool_calls"]), 1)
        feedback = backend.messages[1][-1]
        self.assertEqual(feedback["role"], "tool")
        self.assertEqual(json.loads(feedback["content"])["ok"], False)
        self.assertTrue(json.loads(feedback["content"])["not_executed"])

    def test_truncated_plain_text_does_not_finish_and_reply_is_retained(self):
        class Truncated(NativeBackend):
            def complete(self, *args, **kwargs):
                reply = super().complete(*args, **kwargs)
                self.last_finish_reason = "length" if reply == "Partial" else "stop"
                return reply

        backend = Truncated(["Partial", "Finished"])
        pred, trace = run_agent(self.sample, self.catalog, FakeEnv(), backend)
        self.assertEqual(pred["tool_calls"], [])
        self.assertEqual(len(backend.messages), 2)
        self.assertEqual(trace["stop_reason"], "final_text")
        self.assertEqual(
            [m["role"] for m in backend.messages[1][-2:]], ["assistant", "user"]
        )
        self.assertIn("Partial", backend.messages[1][-2]["content"])

    def test_partial_write_is_kept_and_noop_blocks_remaining_batch(self):
        first = xml("light.set", id="l1", power="on")
        backend = NativeBackend(
            [first + "\n" + xml("light.set", power="off"), "Finished"]
        )
        pred, _ = run_agent(self.sample, self.catalog, FakeEnv(), backend)
        self.assertEqual(len(pred["tool_calls"]), 1)

        class Noop(FakeEnv):
            def call(self, name, args):
                self.calls.append({"name": name, "arguments": args})
                return {"ok": True, "done": False}

        backend = NativeBackend(
            [first + "\n" + xml("light.set", id="l2", power="off"), "Finished"]
        )
        pred, _ = run_agent(self.sample, self.catalog, Noop(), backend)
        self.assertEqual(len(pred["tool_calls"]), 1)

    def test_new_id_from_write_requires_a_new_model_turn(self):
        self.catalog["light.create"] = {
            "name": "light.create",
            "kind": "write",
            "parameters": {"properties": {}},
        }
        self.sample["context"]["installed_apps"]["light"]["tools"].append(
            "light.create"
        )

        class Create(FakeEnv):
            def call(self, name, args):
                if name == "light.create":
                    self.calls.append({"name": name, "arguments": args})
                    return {"ok": True, "id": "fresh_lamp"}
                return super().call(name, args)

        write = xml("light.set", id="fresh_lamp", power="on")
        backend = NativeBackend([xml("light.create") + "\n" + write, write, "Finished"])
        pred, trace = run_agent(self.sample, self.catalog, Create(), backend)
        self.assertEqual(
            [c["name"] for c in pred["tool_calls"]], ["light.create", "light.set"]
        )
        self.assertIn("validation_error", trace["trace"][1])
        self.assertEqual(len(backend.messages), 3)

    def test_missing_info_is_terminal_in_e1(self):
        backend = NativeBackend(
            [
                xml("sys.ask_missing_info", tool_name="light.set", params=["id"])
                + "\n"
                + xml("light.set", id="l1", power="on")
            ]
        )
        pred, trace = run_agent(self.sample, self.catalog, FakeEnv(), backend)
        self.assertEqual(
            [c["name"] for c in pred["tool_calls"]], ["sys.ask_missing_info"]
        )
        self.assertEqual(trace["stop_reason"], "ask_missing_info")

    def test_deadline_and_call_budget_hold_inside_native_batch(self):
        batch = (
            xml("light.set", id="l1", power="on")
            + "\n"
            + xml("light.set", id="l2", power="off")
        )
        pred, trace = run_agent(
            self.sample, self.catalog, FakeEnv(), NativeBackend([batch]), max_calls=1
        )
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertEqual(trace["stop_reason"], "max_calls")
        clock = [0.0]

        class Slow(FakeEnv):
            def call(self, *args, **kwargs):
                result = super().call(*args, **kwargs)
                clock[0] += 1
                return result

        with patch(
            "lifemate.native_agent.time.monotonic", side_effect=lambda: clock[0]
        ):
            pred, trace = run_agent(
                self.sample, self.catalog, Slow(), NativeBackend([batch]), timeout=0.5
            )
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertTrue(trace["timed_out"])

    def test_pipeline_native_input_has_tools_without_gold_or_label_fallback(self):
        row = {
            "id": "example",
            "audio": "audio/final.wav",
            "audio_text": "GOLD_SECRET",
            "context": self.sample["context"],
            "history": [],
            "label": {"final_state": {"secret": "LABEL_SECRET"}},
        }
        backend = NativeBackend(["Finished"])
        pred, trace, _ = run_sample(
            row,
            "train",
            ".",
            self.catalog,
            FakeEnv(),
            backend,
            controller="native",
            transcripts={"audio/final.wav": "synthetic ASR request"},
        )
        visible = json.dumps([backend.messages, backend.tools])
        self.assertNotIn("GOLD_SECRET", visible)
        self.assertNotIn("LABEL_SECRET", visible)
        self.assertIn("synthetic ASR request", visible)
        self.assertTrue(backend.tools[0])
        self.assertEqual(pred["tool_calls"], [])
        self.assertFalse(trace["execution_error"])

    def test_unverified_template_is_rejected(self):
        backend = NativeBackend(["Finished"])
        backend.tokenizer = SimpleNamespace(
            chat_template="unverified JSON-only template"
        )
        with self.assertRaises(ValueError):
            run_agent(self.sample, self.catalog, FakeEnv(), backend)

    def test_unpaired_history_is_not_fabricated(self):
        self.sample["history"] = [
            {
                "role": "assistant",
                "tool_calls": [{"name": "light.list", "arguments": {}}],
                "tool_results": [],
            }
        ]
        with self.assertRaises(ValueError):
            build_messages(self.sample)

    def test_native_decode_preserves_tool_markers_and_removes_only_terminal_eos(self):
        class Tokenizer:
            eos_token_id = 98

            def decode(self, tokens, skip_special_tokens):
                vocab = {1: "<tool_call>", 2: "body", 98: "<turn_end>", 99: "<end>"}
                return "".join(
                    vocab[t]
                    for t in tokens
                    if not skip_special_tokens or t not in {1, 98, 99}
                )

        backend = TransformersBackend.__new__(TransformersBackend)
        backend.tokenizer = Tokenizer()
        backend.model = SimpleNamespace(
            generation_config=SimpleNamespace(eos_token_id=[99])
        )
        self.assertEqual(
            backend.decode_completion([1, 2, 99], native=True), "<tool_call>body"
        )
        self.assertEqual(backend.decode_completion([1, 2, 99]), "body")
        self.assertEqual(
            backend.decode_completion([1, 2, 98], native=True), "<tool_call>body"
        )
        self.assertEqual(
            backend.decode_completion([1, 98, 2], native=True),
            "<tool_call><turn_end>body",
        )
        backend.model.generation_config.eos_token_id = [98, 99]
        self.assertEqual(backend.completion_eos_ids(), [98, 99])

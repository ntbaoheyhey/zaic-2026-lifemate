import copy
import json
import time
import unittest
from unittest.mock import patch

from v22_release_model import MergedBackend
from v24_release_context import CURRENT_REQUEST, MARKER, compact_schema, fit_context

from lifemate.backends import TransformersBackend


class CharacterTokenizer:
    def apply_chat_template(self, messages, **options):
        return self.encode(
            json.dumps([messages, options.get("tools")], ensure_ascii=False)
        )

    def encode(self, text, **options):
        return list(map(ord, text))

    def decode(self, tokens, **options):
        return "".join(map(chr, tokens))


def tool(name, prose="", **properties):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": prose,
            "parameters": {
                "type": "object",
                "required": list(properties),
                "properties": properties,
            },
        },
    }


class ReleaseContextTests(unittest.TestCase):
    def setUp(self):
        self.tokenizer = CharacterTokenizer()
        self.messages = [
            {"role": "system", "content": "Use tools."},
            {"role": "user", "content": CURRENT_REQUEST + "Create a note."},
        ]
        self.tools = [tool("notes.create", content={"type": "string"})]

    def fit(self, messages, tools=None, limit=800):
        result, catalog, receipt = fit_context(
            self.tokenizer,
            messages,
            self.tools if tools is None else tools,
            64,
            limit,
            time.monotonic() + 5,
        )
        if result is not None:
            size = len(self.tokenizer.apply_chat_template(result, tools=catalog))
            self.assertLessEqual(size + 64, limit)
            self.assertEqual(size, receipt["prompt_tokens_after"])
        return result, catalog, receipt

    def test_normal_prompt_reuses_the_exact_research_backend(self):
        backend = MergedBackend.__new__(MergedBackend)
        with patch.object(
            TransformersBackend, "complete", return_value="exact"
        ) as complete:
            self.assertEqual(
                backend.complete(self.messages, 64, 123, self.tools), "exact"
            )
        complete.assert_called_once_with(self.messages, 64, 123, self.tools)
        messages, tools, receipt = self.fit(self.messages)
        self.assertIs(messages, self.messages)
        self.assertIs(tools, self.tools)
        self.assertEqual(receipt["dropped_history_messages"], 0)

    def test_history_removal_keeps_call_result_pairs_current_request_and_schema(self):
        messages = [
            self.messages[0],
            {"role": "user", "content": "old" * 1000},
            {"role": "assistant", "tool_calls": [{"id": "old-call"}]},
            {"role": "tool", "tool_call_id": "old-call", "content": "old state"},
            self.messages[1],
        ]
        original = copy.deepcopy(messages)
        result, tools, receipt = self.fit(messages)
        self.assertEqual(result, self.messages)
        self.assertEqual(tools, self.tools)
        self.assertEqual(messages, original)
        self.assertEqual(receipt["dropped_history_messages"], 3)

    def test_catalog_documentation_removal_preserves_named_properties_and_values(self):
        schema = {
            "type": "object",
            "description": "prose",
            "required": ["description"],
            "properties": {
                "description": {
                    "type": "string",
                    "description": "field prose",
                    "enum": [{"title": "literal value"}],
                }
            },
        }
        compact = compact_schema(schema)
        self.assertEqual(compact["required"], ["description"])
        self.assertEqual(
            compact["properties"]["description"],
            {
                "type": "string",
                "enum": [{"title": "literal value"}],
            },
        )
        tools = [
            tool("notes.create", "long prose " * 1000, description={"type": "string"})
        ]
        result, reduced, receipt = self.fit(self.messages, tools)
        self.assertEqual(result, self.messages)
        self.assertEqual(
            reduced[0]["function"]["parameters"], tools[0]["function"]["parameters"]
        )
        self.assertTrue(receipt["catalog_prose_removed"])

    def test_old_agent_exchange_is_removed_without_orphaning_recent_tool_replies(self):
        recent = [
            {"role": "assistant", "tool_calls": [{"id": "recent"}]},
            {"role": "tool", "tool_call_id": "recent", "content": "latest state"},
        ]
        messages = [
            *self.messages,
            {"role": "assistant", "tool_calls": [{"id": "old"}]},
            {"role": "tool", "tool_call_id": "old", "content": "old" * 1000},
            *recent,
        ]
        result, _, receipt = self.fit(messages)
        self.assertEqual(result, [*self.messages, *recent])
        self.assertEqual(receipt["dropped_agent_messages"], 2)

    def test_huge_single_turn_retains_both_ends_with_explicit_truncation(self):
        messages = [
            self.messages[0],
            {
                "role": "user",
                "content": CURRENT_REQUEST + "START " + "middle " * 10000 + " END",
            },
        ]
        result, tools, receipt = self.fit(messages)
        self.assertTrue(result[-1]["content"].startswith(CURRENT_REQUEST + "START"))
        self.assertTrue(result[-1]["content"].endswith(" END"))
        self.assertIn(MARKER, result[-1]["content"])
        self.assertEqual(receipt["truncated_messages"], 1)
        self.assertEqual(tools[0]["function"]["name"], "notes.create")
        self.assertEqual(
            tools[0]["function"]["parameters"], self.tools[0]["function"]["parameters"]
        )

    def test_oversized_schema_is_removed_whole_and_ask_schema_is_preserved(self):
        tools = [
            tool("sys.ask_missing_info"),
            tool(
                "large.choice",
                choice={
                    "type": "string",
                    "enum": ["value" * 1000],
                },
            ),
        ]
        result, reduced, receipt = self.fit(self.messages, tools)
        self.assertEqual(result, self.messages)
        self.assertEqual(
            [item["function"]["name"] for item in reduced], ["sys.ask_missing_info"]
        )
        self.assertEqual(
            reduced[0]["function"]["parameters"], tools[0]["function"]["parameters"]
        )
        self.assertEqual(receipt["dropped_tools"], ["large.choice"])
        self.assertEqual(len(tools), 2)

    def test_real_release_backend_retries_only_context_overflow_and_records_it(self):
        backend = MergedBackend.__new__(MergedBackend)
        backend.tokenizer, backend.context_limit = self.tokenizer, 800
        backend.start_sample()
        messages = [
            self.messages[0],
            {"role": "user", "content": "old" * 1000},
            self.messages[1],
        ]
        seen = []

        def complete(instance, values, max_tokens, deadline, tools=None):
            seen.append(values)
            size = len(self.tokenizer.apply_chat_template(values, tools=tools))
            if size + max_tokens > instance.context_limit:
                raise ValueError("Context budget exceeded: fixture")
            return "bounded-generation"

        with patch.object(TransformersBackend, "complete", complete):
            self.assertEqual(
                backend.complete(messages, 64, time.monotonic() + 5, self.tools),
                "bounded-generation",
            )
        self.assertEqual(len(seen), 2)
        self.assertEqual(len(backend.context_truncations), 1)
        backend.start_sample()
        self.assertEqual(backend.context_truncations, [])
        with (
            patch.object(
                TransformersBackend, "complete", side_effect=ValueError("model error")
            ),
            self.assertRaisesRegex(ValueError, "model error"),
        ):
            backend.complete(self.messages, 64, time.monotonic() + 5, self.tools)

    def test_large_catalog_is_reduced_with_bounded_rendering_and_whole_schemas(self):
        tools = [
            tool(f"fixture.action{index}", value={"type": "string"})
            for index in range(1323)
        ]
        tools.insert(700, tool("sys.ask_missing_info", question={"type": "string"}))
        original = copy.deepcopy(tools)
        with patch.object(
            self.tokenizer,
            "apply_chat_template",
            wraps=self.tokenizer.apply_chat_template,
        ) as render:
            result, reduced, receipt = self.fit(self.messages, tools, limit=16384)
        self.assertLessEqual(render.call_count, 18)
        self.assertEqual(result, self.messages)
        self.assertEqual(tools, original)
        expected = {item["function"]["name"]: item for item in tools}
        kept = {item["function"]["name"] for item in reduced}
        self.assertIn("sys.ask_missing_info", kept)
        self.assertIn("fixture.action0", kept)
        self.assertEqual(set(receipt["dropped_tools"]), expected.keys() - kept)
        for item in reduced:
            self.assertEqual(
                item["function"]["parameters"],
                expected[item["function"]["name"]]["function"]["parameters"],
            )

    def test_irreducible_template_and_expired_deadline_do_not_generate_overflow(self):
        result, _, receipt = self.fit(self.messages, limit=65)
        self.assertIsNone(result)
        self.assertEqual(receipt["status"], "irreducible_context_overflow")
        with self.assertRaises(TimeoutError):
            fit_context(
                self.tokenizer, self.messages, self.tools, 64, 800, time.monotonic() - 1
            )


if __name__ == "__main__":
    unittest.main()

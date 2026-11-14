"""Synthetic contracts for the default-off v26 grounding controller."""

import copy
import json
import unittest
from unittest.mock import patch

from submission_entrypoint import runtime_config
from test_baseline import item
from test_native_agent import NativeBackend, xml
from v26_controller_replay import RecordedBackend

from lifemate.grounding_controller import (
    UNTRANSLATED_NOTE,
    empty_read_result,
    recovery_candidates,
    recovery_messages,
    render_date_table,
    shorten_search_text,
    untranslated_note,
)
from lifemate.native_agent import build_messages, run_agent


def tool(name, properties=None, required=(), kind="read"):
    return {
        "name": name,
        "kind": kind,
        "parameters": {
            "type": "object",
            "properties": properties or {},
            "required": list(required),
        },
    }


def call(name="fixture.search", **args):
    return {"name": name, "arguments": args}


class FixtureEnv:
    def __init__(self, catalog, response):
        self.catalog, self.response, self.calls = catalog, response, []

    def validate(self, name, args):
        if name not in self.catalog:
            return {"ok": False, "error": "unavailable"}
        required = self.catalog[name]["parameters"].get("required", [])
        return {
            "ok": all(args.get(k) not in (None, "", [], {}) for k in required),
            "error": "missing required argument",
        }

    def call(self, name, args):
        self.calls.append(call(name, **copy.deepcopy(args)))
        return self.response(name, args)

    def get_tool_calls(self):
        return copy.deepcopy(self.calls)

    def get_state_hash(self):
        return "synthetic-state"

    def get_state(self):
        raise AssertionError("No hidden state access")


class GroundingTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {
            "fixture.search": tool("fixture.search", {"query": {"type": "string"}})
        }
        self.sample = item()
        self.sample["context"]["installed_apps"] = {
            "fixture": {"tools": list(self.catalog)}
        }
        self.sample["request"] = "Yêu cầu tổng hợp giả lập."

    def candidates(self, action=None, result=None):
        return recovery_candidates(
            action or call(query="mua violet emerald amber"),
            result or {"ok": True, "items": []},
            self.catalog,
            set(self.catalog),
        )

    def run_fixture(self, replies, response=None, **kwargs):
        env = FixtureEnv(
            self.catalog, response or (lambda n, a: {"ok": True, "items": []})
        )
        backend = NativeBackend(replies)
        with patch("lifemate.native_agent.time.monotonic", return_value=100):
            prediction, trace = run_agent(
                self.sample, self.catalog, env, backend, **kwargs
            )
        return prediction, trace, backend

    def test_shortening_fold_fillers_and_stable_order(self):
        self.assertEqual(
            shorten_search_text("MUA vé violet emerald amber"), "violet emerald"
        )
        self.assertEqual(shorten_search_text("TÌM sự kiện chương trình"), "")
        self.assertEqual(shorten_search_text("aa bbbbb cccc ddddd"), "bbbbb ddddd")

    def test_two_candidates_preserve_nontext_constraints(self):
        self.catalog["fixture.search"]["parameters"]["properties"]["limit"] = {
            "type": "integer"
        }
        candidates = self.candidates(call(query="mua violet emerald amber", limit=7))
        self.assertEqual([x["stage"] for x in candidates], ["shorten", "empty_query"])
        self.assertEqual(
            candidates[1]["action"]["arguments"], {"query": "", "limit": 7}
        )

    def test_no_duplicate_shortening(self):
        self.assertEqual(
            [x["stage"] for x in self.candidates(call(query="violet"))], ["empty_query"]
        )
        self.assertFalse(self.candidates(call(query="")))

    def test_empty_result_definition(self):
        for value in [
            {"ok": True, "items": [], "other": []},
            {"ok": True, "nested": {"items": []}},
            {"ok": True, "done": False, "message": "không tìm thấy dữ liệu giả lập"},
            {"done": False, "message": "not found"},
        ]:
            self.assertTrue(empty_read_result(value))
        for value in [
            {"ok": False, "items": []},
            {"ok": True},
            {"ok": True, "items": [], "other": [1]},
            {"ok": True, "done": False, "message": "permission denied"},
        ]:
            self.assertFalse(empty_read_result(value))

    def test_no_writes_ids_uninstalled_or_enums(self):
        for name, properties, args, kind in [
            (
                "fixture.search",
                {"query": {"type": "string"}},
                {"query": "violet"},
                "write",
            ),
            ("fixture.get", {"id": {"type": "string"}}, {"id": "fixture-id"}, "read"),
            (
                "chat_ott.read_chat",
                {"query": {"type": "string"}},
                {"query": "violet"},
                "read",
            ),
            ("email.read", {"query": {"type": "string"}}, {"query": "violet"}, "read"),
            (
                "fixture.search",
                {"query": {"type": "string", "enum": ["violet"]}},
                {"query": "violet"},
                "read",
            ),
        ]:
            self.catalog = {name: tool(name, properties, kind=kind)}
            self.assertFalse(self.candidates(call(name, **args)))
        self.assertFalse(
            recovery_candidates(
                call(query="violet"), {"ok": True, "items": []}, self.catalog, set()
            )
        )

    def test_travel_removes_only_date_and_type(self):
        for name in ("flights.search", "train_bus_tickets.search"):
            self.catalog = {name: tool(name)}
            action = call(
                name,
                origin="fixture-city-a",
                destination="fixture-city-b",
                date="2032-03-10",
                type="train",
                passengers=2,
            )
            planned = self.candidates(action)
            self.assertEqual(len(planned), 1)
            self.assertEqual(
                planned[0]["action"]["arguments"],
                {
                    "origin": "fixture-city-a",
                    "destination": "fixture-city-b",
                    "passengers": 2,
                },
            )

    def test_stocks_only_installed_read_portfolio(self):
        self.catalog = {
            "stocks.get_quote": tool("stocks.get_quote"),
            "stocks.get_portfolio": tool("stocks.get_portfolio"),
        }
        self.assertEqual(
            self.candidates(call("stocks.get_quote", symbol="FIX"))[0]["action"],
            call("stocks.get_portfolio"),
        )
        self.catalog["stocks.get_portfolio"]["kind"] = "write"
        self.assertFalse(self.candidates(call("stocks.get_quote", symbol="FIX")))
        self.catalog["stocks.list_quotes"] = tool("stocks.list_quotes")
        self.assertEqual(
            self.candidates(call("stocks.get_quote", symbol="FIX"))[0]["action"][
                "name"
            ],
            "stocks.list_quotes",
        )

    def test_off_is_identical_to_explicit_off(self):
        replies = [xml("fixture.search", query="mua violet emerald amber"), "Finished"]
        a = self.run_fixture(replies)
        b = self.run_fixture(
            replies,
            recover_empty_search=False,
            date_table=False,
            untranslated_fallback=False,
        )
        self.assertEqual(a[:2], b[:2])
        self.assertEqual(a[2].messages, b[2].messages)
        self.assertEqual(len(a[0]["tool_calls"]), 1)

    def test_recovery_is_native_assistant_then_actual_tool_result(self):
        pred, trace, backend = self.run_fixture(
            [xml("fixture.search", query="mua violet emerald amber"), "Finished"],
            recover_empty_search=True,
        )
        self.assertEqual(len(pred["tool_calls"]), 3)
        messages = backend.messages[1]
        self.assertEqual([m["role"] for m in messages[-6:]], ["assistant", "tool"] * 3)
        self.assertEqual(messages[-2]["tool_calls"][0]["function"], call(query=""))
        self.assertEqual(json.loads(messages[-1]["content"]), {"ok": True, "items": []})
        self.assertEqual(
            len(
                [
                    r
                    for r in trace["trace"]
                    if r.get("controller_recovery") and r.get("executed")
                ]
            ),
            2,
        )

    def test_recorded_backend_uses_f4_json_tool_protocol(self):
        action = call(query="mua violet emerald amber")
        text = "<tool_call>" + json.dumps(action) + "</tool_call>"
        backend = RecordedBackend(
            [{"step": 0, "model_output": text}],
            '<tool_call> {"name": name, "arguments": arguments} </tool_call>',
        )
        env = FixtureEnv(self.catalog, lambda n, a: {"ok": True, "items": []})
        prediction, _ = run_agent(self.sample, self.catalog, env, backend)
        self.assertEqual(prediction["tool_calls"], [action])

    def test_recovery_stops_after_nonempty_result(self):
        def response(name, args):
            return {
                "ok": True,
                "items": ["synthetic-hit"] if args["query"] == "violet emerald" else [],
            }

        pred, _, _ = self.run_fixture(
            [xml("fixture.search", query="mua violet emerald amber"), "Finished"],
            response,
            recover_empty_search=True,
        )
        self.assertEqual(len(pred["tool_calls"]), 2)

    def test_sample_limit_and_call_budget(self):
        replies = [
            xml("fixture.search", query="mua violet emerald amber"),
            xml("fixture.search", query="mua violet emerald amber"),
            "Finished",
        ]
        pred, _, _ = self.run_fixture(replies, recover_empty_search=True)
        self.assertEqual(len(pred["tool_calls"]), 5)
        pred, _, _ = self.run_fixture(replies, recover_empty_search=True, max_calls=2)
        self.assertEqual(len(pred["tool_calls"]), 2)
        pred, _, _ = self.run_fixture(
            replies[:1] + ["Finished"], recover_empty_search=True, max_recovery_calls=1
        )
        self.assertEqual(len(pred["tool_calls"]), 2)

    def test_deadline_reserve_blocks_recovery(self):
        pred, trace, _ = self.run_fixture(
            [xml("fixture.search", query="mua violet emerald amber")],
            recover_empty_search=True,
            timeout=10,
            max_steps=1,
            min_generation_seconds=10,
        )
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertTrue(
            any(r.get("not_executed") == "recovery deadline" for r in trace["trace"])
        )

    def test_required_travel_date_is_not_bypassed(self):
        name = "flights.search"
        self.catalog = {
            name: tool(
                name,
                {k: {"type": "string"} for k in ("origin", "destination", "date")},
                ["origin", "destination", "date"],
            )
        }
        self.sample["context"]["installed_apps"] = {"flights": {"tools": [name]}}
        pred, trace, _ = self.run_fixture(
            [
                xml(
                    name, origin="fixture-a", destination="fixture-b", date="2032-03-10"
                ),
                "Finished",
            ],
            recover_empty_search=True,
        )
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertTrue(any(r.get("not_executed") == "schema" for r in trace["trace"]))

    def test_required_empty_text_is_not_bypassed(self):
        self.catalog["fixture.search"]["parameters"]["required"] = ["query"]
        pred, trace, _ = self.run_fixture(
            [xml("fixture.search", query="violet"), "Finished"],
            recover_empty_search=True,
        )
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertFalse(any(r.get("controller_recovery") for r in trace["trace"]))

    def test_required_text_fallback_retains_longest_token_and_other_constraints(self):
        parameters = self.catalog["fixture.search"]["parameters"]
        parameters["required"] = ["query"]
        parameters["properties"].update(
            near={"type": "string"}, limit={"type": "integer"}
        )
        candidates = self.candidates(
            call(query="mua violet emerald amber", near="violet amber", limit=7)
        )
        self.assertEqual(
            [candidate["stage"] for candidate in candidates],
            ["shorten", "required_text_token"],
        )
        self.assertEqual(
            candidates[-1]["action"]["arguments"],
            {"query": "emerald", "near": "", "limit": 7},
        )

    def test_required_text_fallback_skips_duplicates_and_fillers(self):
        self.catalog["fixture.search"]["parameters"]["required"] = ["query"]
        for text in ("violet", "TÌM sự kiện chương trình"):
            self.assertFalse(self.candidates(call(query=text)))
        candidates = self.candidates(call(query="violet emerald"))
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["action"], call(query="emerald"))
        self.assertEqual(candidates[0]["stage"], "required_text_token")

    def test_required_text_fallback_preserves_stable_folded_token_order(self):
        self.catalog["fixture.search"]["parameters"]["required"] = ["query"]
        candidates = self.candidates(call(query="mua áááááá violet amber"))
        self.assertEqual(candidates[-1]["action"], call(query="áááááá"))

    def test_required_text_recovery_uses_actual_results_and_native_messages(self):
        self.catalog["fixture.search"]["parameters"]["required"] = ["query"]

        def response(name, args):
            return {
                "ok": True,
                "items": ["synthetic-hit"] if args["query"] == "emerald" else [],
            }

        pred, trace, backend = self.run_fixture(
            [xml("fixture.search", query="mua violet emerald amber"), "Finished"],
            response,
            recover_empty_search=True,
        )
        self.assertEqual(
            pred["tool_calls"],
            [
                call(query="mua violet emerald amber"),
                call(query="violet emerald"),
                call(query="emerald"),
            ],
        )
        last_messages = backend.messages[1][-2:]
        self.assertEqual(
            last_messages[0]["tool_calls"][0]["function"], call(query="emerald")
        )
        self.assertEqual(
            json.loads(last_messages[1]["content"]),
            {"ok": True, "items": ["synthetic-hit"]},
        )
        recoveries = [r for r in trace["trace"] if r.get("controller_recovery")]
        self.assertEqual(len(recoveries), 2)
        self.assertEqual(recoveries[-1]["executed"], call(query="emerald"))

    def test_required_text_recovery_obeys_sample_and_total_call_caps(self):
        self.catalog["fixture.search"]["parameters"]["required"] = ["query"]
        for options in ({"max_recovery_calls": 1}, {"max_calls": 2}):
            pred, _, _ = self.run_fixture(
                [xml("fixture.search", query="mua violet emerald amber"), "Finished"],
                recover_empty_search=True,
                **options,
            )
            self.assertEqual(len(pred["tool_calls"]), 2)
            self.assertEqual(pred["tool_calls"][-1], call(query="violet emerald"))

    def test_repeated_recovery_is_not_reexecuted(self):
        pred, trace, _ = self.run_fixture(
            [
                xml("fixture.search", query="mua violet emerald amber"),
                xml("fixture.search", query="xem violet emerald gold"),
                "Finished",
            ],
            recover_empty_search=True,
            block_repeated_calls=True,
        )
        self.assertEqual(len(pred["tool_calls"]), 4)
        self.assertTrue(
            any(
                r.get("not_executed") == "repeated recovery call"
                for r in trace["trace"]
            )
        )

    def test_recovery_error_retains_actual_call_journal(self):
        def response(name, args):
            if args["query"] == "":
                raise RuntimeError("synthetic failure")
            return {"ok": True, "items": []}

        pred, trace, _ = self.run_fixture(
            [xml("fixture.search", query="violet")], response, recover_empty_search=True
        )
        self.assertEqual(len(pred["tool_calls"]), 2)
        self.assertEqual(trace["stop_reason"], "tool_error")
        self.assertIs(trace["trace"][-1]["controller_recovery"]["fired"], True)

    def test_dates_timezone_leap_day_weekend_and_missing_clock(self):
        sample = {
            "context": {
                "current_time": "2032-02-28T20:00:00Z",
                "timezone": "Asia/Ho_Chi_Minh",
            }
        }
        facts = json.loads(render_date_table(sample).split("\n")[-1])
        self.assertIn("2032-02-29", facts["hôm nay"])
        self.assertIn("2032-03-01", facts["ngày mai"])
        self.assertEqual(len(facts["14 ngày tới"]), 14)
        self.assertEqual(len(facts["tuần này"]), 7)
        self.assertEqual(len(facts["cuối tuần này"]), 2)
        for context in [
            None,
            {},
            {"current_time": "2032-02-29", "timezone": "UTC"},
            {"current_time": "2032-02-29T12:00:00Z", "timezone": "Invalid/Fixture"},
        ]:
            self.assertEqual(render_date_table({"context": context}), "")

    def test_date_table_is_always_in_system_when_clock_exists(self):
        self.sample["context"].update(
            current_time="2032-03-01T12:00:00Z", timezone="UTC"
        )
        off, on = (
            build_messages(self.sample),
            build_messages(self.sample, date_table=True),
        )
        self.assertIn(render_date_table(self.sample), on[0]["content"])
        self.assertEqual(off[1:], on[1:])

    def test_translation_note_only_for_known_language_mismatch(self):
        for text, source, target, expected in [
            ("Tôi cần dữ liệu giả lập", None, "en", True),
            ("this is synthetic", None, "vi", True),
            ("fixture", "en", "vi", True),
            ("fixture", None, "fr", False),
            ("this is synthetic", "en", "en", False),
        ]:
            action = call(
                "translator.translate", text=text, to_lang=target, from_lang=source
            )
            result = {"ok": True, "translation": text}
            self.assertEqual(bool(untranslated_note(action, result)), expected)
            self.assertFalse(
                untranslated_note(action, {"ok": True, "translation": "different"})
            )

    def test_note_appended_to_tool_message_without_changing_result(self):
        name = "translator.translate"
        self.catalog = {
            name: tool(
                name, {k: {"type": "string"} for k in ("text", "to_lang", "from_lang")}
            )
        }
        self.sample["context"]["installed_apps"] = {"translator": {"tools": [name]}}
        response = lambda n, a: {"ok": True, "translation": a["text"]}
        _, trace, backend = self.run_fixture(
            [xml(name, text="synthetic", from_lang="en", to_lang="vi"), "Finished"],
            response,
            untranslated_fallback=True,
        )
        self.assertTrue(backend.messages[1][-1]["content"].endswith(UNTRANSLATED_NOTE))
        self.assertEqual(
            trace["trace"][0]["result"], {"ok": True, "translation": "synthetic"}
        )
        self.assertIs(trace["trace"][0]["controller_recovery"]["fired"], False)

    def test_contract_flags_default_off_and_native_only(self):
        config = runtime_config({})
        for flag in ("recover_empty_search", "date_table", "untranslated_fallback"):
            self.assertIs(config[flag], False)
            self.assertIs(runtime_config({flag: True})[flag], True)
            with self.assertRaises(ValueError):
                runtime_config({"controller": "baseline", flag: True})
        for bad in (0, 4, True, 2.5):
            with self.assertRaises(ValueError):
                runtime_config({"max_recovery_calls": bad})

    def test_published_conversation_does_not_alias_action(self):
        action = call(query="violet")
        messages = recovery_messages(
            action, {"ok": True, "items": []}, "fixture-recovery"
        )
        action["arguments"]["query"] = "changed"
        self.assertEqual(
            messages[0]["tool_calls"][0]["function"]["arguments"]["query"], "violet"
        )


if __name__ == "__main__":
    unittest.main()

import copy
import unittest

from submission_entrypoint import runtime_config
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.empty_read_feedback import empty_read_feedback
from lifemate.native_agent import run_agent
from lifemate.pipeline import run_sample


class EmptyReadFeedbackTests(unittest.TestCase):
    def setUp(self):
        self.call = {"name": "contacts.search", "arguments": {"query": "Mai"}}
        self.result = {"ok": True, "contacts": []}
        self.catalog = {"contacts.search": {"kind": "read"}}

    def test_only_filtered_successful_empty_reads(self):
        before = copy.deepcopy((self.call, self.result, self.catalog))
        feedback = empty_read_feedback(self.call, self.result, self.catalog)
        self.assertEqual(feedback["empty_fields"], ["contacts"])
        self.assertEqual((self.call, self.result, self.catalog), before)
        self.assertIn("không nới bộ lọc", feedback["content"])
        self.assertNotIn("Mai", feedback["content"])
        for result in (
            None,
            {},
            {"ok": False, "contacts": []},
            {"ok": True},
            {"ok": True, "done": False, "contacts": []},
            {"ok": True, "contacts": [{"id": "c1"}]},
            {"ok": True, "contacts": [], "other": [1]},
            {"ok": True, "nested": {"contacts": []}},
        ):
            self.assertIsNone(empty_read_feedback(self.call, result, self.catalog))
        for args in ({}, {"query": ""}, {"query": None}):
            call = {**self.call, "arguments": args}
            self.assertIsNone(empty_read_feedback(call, self.result, self.catalog))

    def test_writes_unknown_tools_and_nested_state_do_not_trigger(self):
        for catalog in (
            {},
            {"contacts.search": {}},
            {"contacts.search": {"kind": "write"}},
        ):
            self.assertIsNone(empty_read_feedback(self.call, self.result, catalog))
        result = {"ok": True, "hidden": {"contacts": []}}
        self.assertIsNone(empty_read_feedback(self.call, result, self.catalog))

    def run_native(self, enabled, max_steps=3):
        class Env(FakeEnv):
            def call(self, name, args):
                super().call(name, args)
                return {"ok": True, "contacts": []}

        sample = item()
        sample["context"]["installed_apps"]["contacts"] = {"tools": ["contacts.search"]}
        sample["label"] = {"secret": "FORBIDDEN_LABEL"}
        catalog = {
            **CATALOG,
            "contacts.search": {
                "name": "contacts.search",
                "kind": "read",
                "parameters": {"properties": {"query": {"type": "string"}}},
            },
        }
        backend = NativeBackend(
            [
                xml("contacts.search", query="Mai"),
                xml("contacts.search", query="Hải"),
                "",
            ]
        )
        env = Env()
        pred, trace = run_agent(
            sample,
            catalog,
            env,
            backend,
            empty_read_review=enabled,
            max_steps=max_steps,
        )
        self.assertEqual(pred["tool_calls"], env.get_tool_calls())
        return pred, trace, backend

    def test_feedback_once_after_actual_observation(self):
        a, _, control = self.run_native(False)
        b, trace, backend = self.run_native(True)
        self.assertEqual(a, b)
        self.assertEqual(control.messages[0], backend.messages[0])
        self.assertEqual(len(backend.messages), 3)
        second = backend.messages[1]
        self.assertEqual(second[-2]["role"], "tool")
        self.assertIn("danh sách contacts rỗng", second[-1]["content"])
        self.assertEqual(sum("empty_read_feedback" in e for e in trace["trace"]), 1)
        self.assertEqual(backend.messages[2][-1]["role"], "tool")
        self.assertNotIn("FORBIDDEN_LABEL", second[-1]["content"])

    def test_no_extra_generation_or_budget_extension(self):
        pred, trace, backend = self.run_native(True, max_steps=1)
        self.assertEqual(len(backend.messages), 1)
        self.assertEqual(len(pred["tool_calls"]), 1)
        self.assertEqual(trace["stop_reason"], "max_steps")

    def test_runtime_opt_in_and_native_only(self):
        self.assertFalse(runtime_config({})["empty_read_review"])
        self.assertTrue(
            runtime_config({"empty_read_review": True})["empty_read_review"]
        )
        with self.assertRaises(ValueError):
            runtime_config({"empty_read_review": "true"})
        with self.assertRaisesRegex(ValueError, "native only"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                NativeBackend([]),
                controller="baseline",
                empty_read_review=True,
            )

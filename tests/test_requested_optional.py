import copy
import unittest

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import SYSTEM, build_messages, run_agent
from lifemate.pipeline import run_sample
from lifemate.requested_optional import (
    OPTIONAL_RULE,
    REQUESTED_OPTIONAL_RULE,
    requested_optional,
)


class RequestedOptionalTests(unittest.TestCase):
    def test_scoped_instruction_preserves_other_rules_and_rejects_drift(self):
        changed = requested_optional(SYSTEM)
        self.assertEqual(
            changed.replace(REQUESTED_OPTIONAL_RULE, OPTIONAL_RULE), SYSTEM
        )
        for text in ("", OPTIONAL_RULE * 2):
            with self.assertRaises(ValueError):
                requested_optional(text)

    def test_context_history_and_request_are_unmodified_and_labels_excluded(self):
        value = item()
        value["request"] = "Giao hai phần cơm về địa chỉ lần trước."
        value["label"] = {"address": "HIDDEN_LABEL_ADDRESS"}
        value["final_state"] = {"address": "HIDDEN_FINAL_ADDRESS"}
        original = copy.deepcopy(value)
        baseline = build_messages(value)
        candidate = build_messages(value, requested_optional_prompt=True)
        self.assertEqual(value, original)
        self.assertEqual(candidate[1:], baseline[1:])
        self.assertEqual(
            candidate[0]["content"].replace(REQUESTED_OPTIONAL_RULE, OPTIONAL_RULE),
            baseline[0]["content"],
        )
        self.assertNotIn("HIDDEN_", str(candidate))

    def test_opt_in_passes_through_actual_calls_without_filling_arguments(self):
        results = []
        for enabled in (False, True):
            backend = NativeBackend(
                [xml("light.list"), xml("light.set", id="l1", power="on"), ""]
            )
            env = FakeEnv()
            pred, trace = run_agent(
                item(), CATALOG, env, backend, requested_optional_prompt=enabled
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(backend.messages), 3)
            self.assertEqual(
                REQUESTED_OPTIONAL_RULE in backend.messages[0][0]["content"], enabled
            )
            results.append((pred, trace["stop_reason"]))
        self.assertEqual(results[0], results[1])

    def test_final_response_does_not_force_retry_or_invent_a_read(self):
        backend = NativeBackend([""])
        pred, _ = run_agent(
            item(), CATALOG, FakeEnv(), backend, requested_optional_prompt=True
        )
        self.assertEqual(pred["tool_calls"], [])
        self.assertEqual(len(backend.messages), 1)

    def test_other_controller_refuses_flag(self):
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                NativeBackend([]),
                requested_optional_prompt=True,
            )

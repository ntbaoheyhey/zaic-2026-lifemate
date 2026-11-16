import copy
import unittest

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import SYSTEM, build_messages, run_agent
from lifemate.partial_capability import (
    CAPABILITY_RULE,
    PARTIAL_CAPABILITY_RULE,
    partial_capability,
)
from lifemate.pipeline import run_sample


class PartialCapabilityTests(unittest.TestCase):
    def test_exact_instruction_replacement(self):
        changed = partial_capability(SYSTEM)
        self.assertEqual(
            changed.replace(PARTIAL_CAPABILITY_RULE, CAPABILITY_RULE), SYSTEM
        )
        self.assertNotIn(CAPABILITY_RULE, changed)
        self.assertIn("phần phụ thuộc kết quả chưa có", changed)

    def test_source_drift_fails_closed(self):
        for text in ("", CAPABILITY_RULE * 2):
            with self.assertRaises(ValueError):
                partial_capability(text)

    def test_opt_in_preserves_input_history_and_context(self):
        value = item()
        value["request"] = "Tìm công thức làm bánh và bật đèn giúp tôi."
        value["label"] = {"secret": "DO_NOT_READ_LABEL"}
        before = copy.deepcopy(value)
        control = build_messages(value)
        candidate = build_messages(value, partial_capability_prompt=True)
        self.assertEqual(value, before)
        self.assertEqual(candidate[1:], control[1:])
        self.assertEqual(
            candidate[0]["content"].replace(PARTIAL_CAPABILITY_RULE, CAPABILITY_RULE),
            control[0]["content"],
        )
        self.assertNotIn("DO_NOT_READ_LABEL", str(candidate))

    def test_native_execution_records_only_actual_calls(self):
        results = []
        for enabled in (False, True):
            backend = NativeBackend(
                [xml("light.list"), xml("light.set", id="l1", power="on"), ""]
            )
            env = FakeEnv()
            pred, trace = run_agent(
                item(), CATALOG, env, backend, partial_capability_prompt=enabled
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(backend.messages), 3)
            self.assertEqual(
                PARTIAL_CAPABILITY_RULE in backend.messages[0][0]["content"], enabled
            )
            results.append((pred, trace["stop_reason"]))
        self.assertEqual(results[0], results[1])

    def test_empty_stop_does_not_force_retry(self):
        backend = NativeBackend([""])
        pred, _ = run_agent(
            item(), CATALOG, FakeEnv(), backend, partial_capability_prompt=True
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
                partial_capability_prompt=True,
            )

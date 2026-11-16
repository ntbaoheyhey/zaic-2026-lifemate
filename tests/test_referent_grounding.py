import copy
import unittest

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import SYSTEM, build_messages, run_agent
from lifemate.partial_capability import PARTIAL_CAPABILITY_RULE
from lifemate.pipeline import run_sample
from lifemate.referent_grounding import (
    GROUNDED_REFERENT_RULE,
    REFERENCE_RULE,
    referent_grounding,
)


class ReferentGroundingTests(unittest.TestCase):
    def test_only_reference_instruction_changes_and_drift_is_rejected(self):
        changed = referent_grounding(SYSTEM)
        self.assertEqual(
            changed.replace(GROUNDED_REFERENT_RULE, REFERENCE_RULE), SYSTEM
        )
        for text in ("", REFERENCE_RULE * 2):
            with self.assertRaises(ValueError):
                referent_grounding(text)

    def test_sample_data_is_unchanged_and_hidden_fields_never_enter_prompt(self):
        value = item()
        value["request"] = "Đổi giờ giao kiện hàng đó sang tối nay."
        value["label"] = {"tracking_id": "HIDDEN_LABEL_ID"}
        value["final_state"] = {"tracking_id": "HIDDEN_FINAL_ID"}
        original = copy.deepcopy(value)
        baseline = build_messages(value)
        candidate = build_messages(value, referent_grounding_prompt=True)
        self.assertEqual(value, original)
        self.assertEqual(candidate[1:], baseline[1:])
        self.assertEqual(
            candidate[0]["content"].replace(GROUNDED_REFERENT_RULE, REFERENCE_RULE),
            baseline[0]["content"],
        )
        self.assertNotIn("HIDDEN_", str(candidate))

    def test_promoted_capability_rule_and_other_messages_are_preserved(self):
        baseline = build_messages(item(), partial_capability_prompt=True)
        candidate = build_messages(
            item(), partial_capability_prompt=True, referent_grounding_prompt=True
        )
        self.assertIn(PARTIAL_CAPABILITY_RULE, candidate[0]["content"])
        self.assertEqual(candidate[1:], baseline[1:])
        self.assertEqual(
            candidate[0]["content"].replace(GROUNDED_REFERENT_RULE, REFERENCE_RULE),
            baseline[0]["content"],
        )

    def test_opt_in_keeps_observed_results_and_actual_calls(self):
        results = []
        for enabled in (False, True):
            backend = NativeBackend(
                [xml("light.list"), xml("light.set", id="l1", power="on"), ""]
            )
            env = FakeEnv()
            pred, trace = run_agent(
                item(), CATALOG, env, backend, referent_grounding_prompt=enabled
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(backend.messages), 3)
            self.assertEqual(
                GROUNDED_REFERENT_RULE in backend.messages[0][0]["content"], enabled
            )
            results.append((pred, trace["stop_reason"], backend.messages[-1][1:]))
        self.assertEqual(results[0], results[1])

    def test_final_response_does_not_inject_a_clarification_or_retry(self):
        backend = NativeBackend([""])
        pred, _ = run_agent(
            item(), CATALOG, FakeEnv(), backend, referent_grounding_prompt=True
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
                referent_grounding_prompt=True,
            )

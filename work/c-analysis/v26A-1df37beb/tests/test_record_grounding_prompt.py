import copy
import unittest

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import SYSTEM_RECORD_GROUNDING, build_messages, run_agent
from lifemate.pipeline import run_sample


class RecordGroundingPromptTests(unittest.TestCase):
    def test_only_opted_in_system_instruction_changes(self):
        value = item()
        value["label"] = {"secret": "DO_NOT_READ_LABEL"}
        before = copy.deepcopy(value)
        control = build_messages(value)
        candidate = build_messages(value, record_grounding_prompt=True)
        self.assertEqual(value, before)
        self.assertEqual(control[1:], candidate[1:])
        self.assertEqual(
            candidate[0]["content"].replace("\n" + SYSTEM_RECORD_GROUNDING, ""),
            control[0]["content"],
        )
        self.assertNotIn("DO_NOT_READ_LABEL", str(candidate))

    def test_flag_does_not_rewrite_or_insert_actual_calls(self):
        outcomes = []
        for enabled in [False, True]:
            backend = NativeBackend(
                [xml("light.list"), xml("light.set", id="l1", power="on"), ""]
            )
            env = FakeEnv()
            pred, trace = run_agent(
                item(), CATALOG, env, backend, record_grounding_prompt=enabled
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(backend.messages), 3)
            self.assertEqual(
                SYSTEM_RECORD_GROUNDING in backend.messages[0][0]["content"], enabled
            )
            outcomes.append((pred, trace["stop_reason"]))
        self.assertEqual(outcomes[0], outcomes[1])

    def test_non_native_controller_refuses_flag(self):
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                NativeBackend([]),
                record_grounding_prompt=True,
            )

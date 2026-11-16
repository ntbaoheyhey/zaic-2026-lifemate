"""T039 guards retain failures and refuse arithmetic before provenance."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_isolated_sdpa as child


class IsolatedWrapperTests(unittest.TestCase):
    def case(self, fail=None, final=False):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        events = []
        guards = 0

        def prepare():
            events.append("prepare")
            if fail == "prepare":
                raise ValueError("prepare failed")

        def guard():
            nonlocal guards
            guards += 1
            events.append("guard")
            if fail == "guard" or (final and guards == 2):
                raise ValueError("source failed")

        def device():
            events.append("device")
            if fail == "device":
                raise ValueError("not T4x2")

        def observe(phase, previous):
            events.append(phase)
            if phase == "after" and final:
                raise ValueError("native failed")
            return {"accepted": not (phase == "before" and fail == "before")}

        def operation():
            events.append("component")
            if fail == "component":
                raise ValueError("component failed")
            return {"complete": True, "classification": "non_reproduction_on_fixture"}

        result = child.execute(
            Path(temp.name) / "output",
            prepare=prepare,
            observe=observe,
            source_guard=guard,
            device_gate=device,
            operation=operation,
        )
        return result, events

    def test_success_and_final_guards(self):
        result, events = self.case()
        self.assertTrue(result["complete"])
        self.assertFalse(result["readiness_granted"])
        self.assertEqual(
            events,
            ["prepare", "guard", "device", "before", "component", "after", "guard"],
        )

    def test_every_pre_arithmetic_failure_attempts_both_final_guards(self):
        for failure in ["prepare", "guard", "device", "before"]:
            with self.subTest(failure=failure):
                result, events = self.case(failure)
                self.assertFalse(result["complete"])
                self.assertFalse(result["component_started"])
                self.assertNotIn("component", events)
                self.assertEqual(events[-2:], ["after", "guard"])

    def test_component_and_both_final_errors_retained(self):
        result, _events = self.case("component", True)
        self.assertFalse(result["complete"])
        self.assertTrue(result["component_started"])
        self.assertEqual(result["error"]["message"], "component failed")
        self.assertEqual(result["final_provenance_error"]["message"], "native failed")
        self.assertEqual(result["final_source_error"]["message"], "source failed")

    def test_last_route_drift_cannot_mark_complete(self):
        result, _ = self.case(final=True)
        self.assertTrue(result["component_complete"])
        self.assertFalse(result["complete"])
        self.assertEqual(result["classification"], "incomplete_or_failed")

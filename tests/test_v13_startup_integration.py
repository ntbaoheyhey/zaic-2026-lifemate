"""Real child entry point with artificial provenance, startup files and arithmetic."""

import json
import sys
import types
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import test_v13_startup_evidence as fixtures

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_isolated_sdpa as child
import v13_provenance_probe as provenance
import v13_startup_evidence as startup


class StartupIntegrationTests(unittest.TestCase):
    def run_case(self, failure=None, linked=False):
        fixture = fixtures.StartupEvidenceTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        if linked:
            fixture.make_symlink()
        root = fixture.root
        bundle = root / "bundle"
        bundle.mkdir()
        (bundle / "closure.json").write_text("{}\n")
        (bundle / "requirements.txt").write_text("fixture==1\n")
        references = root / "references.json"
        references.write_text("{}\n")
        pip_check = root / "pip-check.json"
        pip_check.write_text(
            json.dumps({**fixture.pip, "stdout": "No broken requirements found.\n"})
        )
        output = root / "output"
        events = []
        torch = types.ModuleType("torch")
        torch.nn = types.SimpleNamespace(
            functional=types.SimpleNamespace(scaled_dot_product_attention=object())
        )
        torch.cuda = types.SimpleNamespace(
            device_count=lambda: 2,
            get_device_capability=lambda index: (7, 5),
            get_device_name=lambda index: "Tesla T4",
        )
        original_observe = startup.observe

        def observe_startup(pip, **kwargs):
            events.append("startup")
            return original_observe(
                pip,
                modules=fixture.modules,
                hooks=fixture.hooks,
                resolver=fixture.resolved.get,
                base_prefix=root,
                expected_source=fixture.identity,
                **kwargs,
            )

        def observe_runtime(closure, refs, site, path, **kwargs):
            events.append(Path(path).stem)
            return {"accepted": True, "tracked": {}, "complete_observation": True}

        def operation(config, path, provenance_check):
            events.append("component_stub")
            provenance_check()
            if failure in ("final_source", "component_and_final"):
                fixture.source.write_text("# changed at final boundary\n")
            if failure == "late_retarget":
                alternate = root / "late-same-bytes.py"
                alternate.write_bytes(fixture.source.read_bytes())
                fixture.source.unlink()
                fixture.source.symlink_to(alternate)
            if failure in ("component", "component_and_final"):
                raise ValueError("artificial component error")
            return {"complete": True, "classification": "artificial_only"}

        if failure == "pre_source":
            fixture.source.write_text("# unreviewed source\n")
        if failure == "pre_hook":
            fixture.hooks.insert(0, object())
        argv = ["child"]
        arguments = {
            "bundle": bundle,
            "references": references,
            "pip-check": pip_check,
            "venv": root / "venv",
            "output": output,
            "approved-manifest-sha": "artificial",
            "references-sha": provenance.fingerprint(references)["sha256"],
            "pip-check-sha": provenance.fingerprint(pip_check)["sha256"],
        }
        for name, value in arguments.items():
            argv.extend(["--" + name, str(value)])
        with ExitStack() as stack:
            stack.enter_context(patch.object(sys, "argv", argv))
            stack.enter_context(patch.dict(sys.modules, {"torch": torch}))
            stack.enter_context(
                patch.object(startup, "SETUPTOOLS_SOURCE", fixture.hook_identity)
            )
            stack.enter_context(
                patch.object(startup, "observe", side_effect=observe_startup)
            )
            stack.enter_context(
                patch.object(child, "verify_payload", return_value={"component": {}})
            )
            stack.enter_context(
                patch.object(child, "validate_closure", return_value={})
            )
            stack.enter_context(patch.object(child.isolated, "check_startup"))
            stack.enter_context(
                patch.object(child.isolated, "process_evidence", return_value={})
            )
            stack.enter_context(
                patch.object(child.isolated, "startup_state", return_value={})
            )
            stack.enter_context(
                patch.object(
                    child.isolated,
                    "import_fixed_modules",
                    return_value={"torch": torch},
                )
            )
            stack.enter_context(
                patch.object(child.isolated, "observe", side_effect=observe_runtime)
            )
            stack.enter_context(
                patch.object(child, "run_component", side_effect=operation)
            )
            if failure:
                with self.assertRaises(SystemExit) as raised:
                    child.main()
                self.assertEqual(raised.exception.code, 1)
            else:
                child.main()
        return output, events

    def test_real_entrypoint_records_three_startup_boundaries(self):
        output, events = self.run_case()
        summary = json.loads((output / "summary.json").read_text())
        self.assertTrue(summary["complete"])
        self.assertEqual(summary["startup_kind"], "reviewed_early_failure")
        self.assertEqual(events.count("component_stub"), 1)
        for boundary in ("preimport", "before", "after"):
            evidence = json.loads((output / f"startup-{boundary}.json").read_text())
            self.assertTrue(evidence["accepted"])
            self.assertTrue(
                evidence["earlier_process_witness"]["not_actual_child_stderr"]
            )

    def test_pre_arithmetic_refusals_preserve_final_runtime_and_startup(self):
        for failure in ("pre_source", "pre_hook"):
            with self.subTest(failure=failure):
                output, events = self.run_case(failure)
                summary = json.loads((output / "summary.json").read_text())
                self.assertFalse(summary["complete"])
                self.assertFalse(summary["component_started"])
                self.assertNotIn("component_stub", events)
                self.assertIn("after", events)
                self.assertTrue((output / "startup-after.json").is_file())
                self.assertIn("final_provenance_error", summary)
                self.assertIn("final_source_error", summary)

    def test_symlink_entrypoint_and_late_same_byte_retarget(self):
        output, events = self.run_case(linked=True)
        self.assertTrue(json.loads((output / "summary.json").read_text())["complete"])
        self.assertIn("component_stub", events)
        output, events = self.run_case("late_retarget", linked=True)
        summary = json.loads((output / "summary.json").read_text())
        self.assertFalse(summary["complete"])
        self.assertTrue(summary["component_started"])
        self.assertIn("after", events)
        self.assertIn("final_provenance_error", summary)
        self.assertIn("final_source_error", summary)
        startup_after = json.loads((output / "startup-after.json").read_text())
        self.assertTrue(
            any(
                x["boundary"] == "previous" and not x["same_file"]
                for x in startup_after["final_rechecks"]
            )
        )

    def test_component_exception_and_final_startup_drift_remain_separate(self):
        for failure in ("component", "final_source", "component_and_final"):
            with self.subTest(failure=failure):
                output, events = self.run_case(failure)
                summary = json.loads((output / "summary.json").read_text())
                self.assertFalse(summary["complete"])
                self.assertTrue(summary["component_started"])
                self.assertIn("after", events)
                self.assertEqual(summary["classification"], "incomplete_or_failed")
                if failure != "component":
                    self.assertIn("final_provenance_error", summary)
                    self.assertIn("final_source_error", summary)
                if failure != "final_source":
                    self.assertEqual(
                        summary["error"]["message"], "artificial component error"
                    )

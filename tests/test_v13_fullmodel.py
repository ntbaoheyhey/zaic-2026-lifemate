"""T044 fresh-process lifecycle and durable errors with artificial callbacks."""

import argparse
import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_fullmodel as fullmodel
import v13_fullmodel_contract as contract
import v13_generated_runtime as generated
import v13_isolated_install as installer
import v13_provenance_probe as p
import v13_startup_evidence as startup


def initial(strict=False):
    return {
        "tensors": {"adapter": {"finite": True, "sha256": "artificial"}},
        "non_tensor_sha256": "artificial",
        "devices": {},
        "frozen": {},
        "frozen_devices": {},
        "metadata": {},
        "flags": {"deterministic_algorithms": strict, "deterministic_warn_only": False},
    }


def policy(strict=False):
    return {
        "deterministic": strict,
        "warn_only": False,
        "fill_uninitialized_memory": True,
        "effective_fill": strict,
        "inductor_present": True,
        "inductor_deterministic": strict,
        "CUBLAS_WORKSPACE_CONFIG": None,
        "TORCHINDUCTOR_DETERMINISTIC": None,
        "FLA_DISABLE_BACKEND_DISPATCH": None,
    }


class LifecycleTests(unittest.TestCase):
    def case(self, failure=None, mode="strict", finalize=False):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name) / "run"
        events = []

        def step(name):
            events.append(name)
            if name == failure:
                raise ValueError("artificial " + name)

        def observe(phase, previous, loaded):
            step(phase)
            return {"accepted": True, "startup": {"kind": "explicit_absence"}}

        def operation():
            step("operation")
            return {
                "passed_finite_protocol": True,
                "diagnosis": {"classification": "artificial_exact"},
            }

        def capture():
            step("capture")
            return {"loaded": "artificial"}

        def finish():
            step("finalize")
            return {"accepted": True}

        result = fullmodel.execute_mode(
            root,
            mode,
            prepare=lambda: step("prepare"),
            load=lambda: step("load"),
            capture=capture,
            set_mode=lambda value: step("set:" + str(value)),
            observe=observe,
            guard=lambda: step("guard"),
            operation=operation,
            finalize=finish if finalize else None,
        )
        self.assertEqual(json.loads((root / "summary.json").read_text()), result)
        return result, events, root

    def test_fresh_load_and_capture_precede_mode_and_actual_core(self):
        result, events, root = self.case()
        self.assertTrue(result["complete"])
        self.assertEqual(
            events,
            [
                "prepare",
                "guard",
                "load",
                "capture",
                "set:True",
                "before",
                "guard",
                "operation",
                "after",
                "guard",
            ],
        )
        self.assertTrue((root / "loaded-initial.json").is_file())

    def test_default_mode_explicitly_sets_false(self):
        result, events, _ = self.case(mode="default")
        self.assertTrue(result["complete"])
        self.assertIn("set:False", events)

    def test_each_early_failure_retains_independent_final_checks(self):
        for failure in (
            "prepare",
            "guard",
            "load",
            "capture",
            "set:True",
            "before",
            "operation",
        ):
            with self.subTest(failure=failure):
                result, events, _ = self.case(failure)
                self.assertFalse(result["complete"])
                self.assertEqual(events[-2:], ["after", "guard"])
                self.assertEqual(result["error"]["message"], "artificial " + failure)

    def test_final_observer_failure_keeps_source_guard(self):
        result, events, _ = self.case("after")
        self.assertFalse(result["complete"])
        self.assertTrue(result["final_sources_accepted"])
        self.assertEqual(events[-1], "guard")

    def test_finalization_runs_after_failed_operation_and_guards(self):
        for failure in ("operation", "after", "guard", "finalize"):
            with self.subTest(failure=failure):
                result, events, _ = self.case(failure, finalize=True)
                self.assertFalse(result["complete"])
                self.assertEqual(events[-1], "finalize")
                self.assertIn("after", events)
                if failure == "finalize":
                    self.assertIn("generated_final_error", result)

    def test_output_reuse_refuses(self):
        _, _, root = self.case()
        with self.assertRaises(FileExistsError):
            fullmodel.execute_mode(
                root,
                "default",
                prepare=None,
                load=None,
                capture=None,
                set_mode=None,
                observe=None,
                guard=None,
                operation=None,
            )

    def test_unknown_mode_refuses_before_callbacks(self):
        with self.assertRaises(ValueError):
            self.case(mode="unknown")


class PairTests(unittest.TestCase):
    def case(self, failure=None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        args = argparse.Namespace(
            output=root / "observation",
            bundle=root / "bundle",
            approved_manifest_sha="artificial",
            model=root / "model",
            venv=root / "venv",
            references=root / "references.json",
            references_sha="artificial",
            pip_check=root / "pip-check.json",
            pip_check_sha="artificial",
        )
        args.pip_check.write_text("{}")
        calls = []

        def run(argv, **kwargs):
            mode = argv[argv.index("--mode") + 1]
            calls.append(mode)
            self.assertEqual(argv[1], "-I")
            self.assertEqual(argv[4], str(args.bundle))
            self.assertFalse(kwargs["check"])
            output = Path(argv[argv.index("--output") + 1])
            output.mkdir()
            journal = output / "generated-events.jsonl"
            journal.write_text("")
            cache_sha = argv[argv.index("--generated-cache-sha") + 1]
            transfer = {
                "pid": 123 if mode == "default" else 456,
                "mode": mode,
                "journal": str(journal),
                "journal_sha256": generated.file_hash(journal),
                "cache_record_sha256": cache_sha,
                "creations": [],
            }
            prior = None
            if mode == "strict":
                prior = {
                    "path": argv[argv.index("--prior-creations") + 1],
                    "sha256": argv[argv.index("--prior-creations-sha") + 1],
                }
            p.atomic(output / "generated-creations.json", transfer)
            p.atomic(
                output / "generated-final.json", {**transfer, "prior_transfer": prior}
            )
            child = {
                "complete": not (failure == "default-error" and mode == "default"),
                "startup_kind": "explicit_absence",
            }
            p.atomic(output / "summary.json", child)
            loaded = {"identity": "shared"}
            if failure == "loaded-state" and mode == "strict":
                loaded["identity"] = "different"
            p.atomic(output / "loaded-initial.json", loaded)
            snapshot = initial(mode == "strict")
            if failure == "actual-state" and mode == "strict":
                snapshot["non_tensor_sha256"] = "different"
            audit = [{"kind": "live_boundary", "boundary": "A0", "snapshot": snapshot}]
            if failure == "duplicate-a0" and mode == "strict":
                audit *= 2
            (output / "diagnostic").mkdir()
            (output / "diagnostic/audit.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in audit)
            )
            observed_policy = policy(mode == "strict")
            if failure == "policy" and mode == "strict":
                observed_policy["inductor_deterministic"] = False
            for phase in ("set", "before", "after"):
                p.atomic(output / f"policy-{phase}.json", observed_policy)
            if failure == "within-mode-policy" and mode == "strict":
                observed_policy["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
                p.atomic(output / "policy-after.json", observed_policy)
            if failure == "missing-summary" and mode == "default":
                (output / "summary.json").unlink()
            return subprocess.CompletedProcess(
                argv, 0 if child["complete"] else 1, "", ""
            )

        with (
            patch.object(contract, "verify_inventory", return_value={}),
            patch.object(
                startup,
                "observe",
                return_value={"accepted": True, "kind": "explicit_absence"},
            ),
        ):
            result = fullmodel.run_pair(args, run=run)
        self.assertEqual(json.loads((args.output / "summary.json").read_text()), result)
        self.assertEqual(calls, ["default", "strict"])
        return result

    def test_two_fresh_children_with_matching_actual_a0(self):
        self.assertTrue(self.case()["complete"])

    def test_default_failure_preserves_strict_attempt_and_both_results(self):
        result = self.case("default-error")
        self.assertFalse(result["complete"])
        self.assertTrue(result["modes"][1]["complete"])
        self.assertFalse(result["modes"][0]["complete"])

    def test_missing_first_summary_still_runs_second_mode(self):
        result = self.case("missing-summary")
        self.assertFalse(result["complete"])
        self.assertIn("error", result["modes"][0])
        self.assertTrue(result["modes"][1]["complete"])

    def test_cross_mode_mismatches_refuse(self):
        for failure in (
            "loaded-state",
            "actual-state",
            "duplicate-a0",
            "policy",
            "within-mode-policy",
        ):
            with self.subTest(failure=failure):
                self.assertFalse(self.case(failure)["complete"])


class PolicyTests(unittest.TestCase):
    def test_only_three_checked_derivatives_differ(self):
        self.assertTrue(fullmodel.verify_policies(policy(), policy(True)))

    def test_each_missing_or_extra_policy_field_refuses(self):
        for key in policy():
            with self.subTest(key=key):
                value = policy(True)
                del value[key]
                with self.assertRaises(ValueError):
                    fullmodel.verify_policies(policy(), value)
        value = {**policy(True), "extra": None}
        with self.assertRaises(ValueError):
            fullmodel.verify_policies(policy(), value)

    def test_non_boolean_policy_fields_refuse(self):
        for key in fullmodel.POLICY_BOOLEANS:
            for substitute in (None, 0, 1, "false", [], {}):
                with self.subTest(key=key, substitute=substitute):
                    value = policy(True)
                    value[key] = substitute
                    with self.assertRaises(ValueError):
                        fullmodel.verify_policies(policy(), value)

    def test_wrong_mode_and_inductor_derivatives_refuse(self):
        for strict in (False, True):
            for key in ("deterministic", "effective_fill", "inductor_deterministic"):
                with self.subTest(strict=strict, key=key):
                    value = policy(strict)
                    value[key] = not strict
                    with self.assertRaises(ValueError):
                        fullmodel.verify_policy(value, strict)
        for key in ("inductor_present", "warn_only"):
            value = policy(True)
            value[key] = not value[key]
            with self.assertRaises(ValueError):
                fullmodel.verify_policy(value, True)

    def test_changed_or_invalid_environment_refuses(self):
        for key in fullmodel.POLICY_ENVIRONMENT:
            for substitute in ("changed", 0, False, [], {}):
                with self.subTest(key=key, substitute=substitute):
                    value = policy(True)
                    value[key] = substitute
                    with self.assertRaises(ValueError):
                        fullmodel.verify_policies(policy(), value)

    def test_shared_fill_and_environment_are_preserved(self):
        default, strict = policy(), policy(True)
        for value in (default, strict):
            value["fill_uninitialized_memory"] = False
            value["effective_fill"] = False
            value["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
        self.assertTrue(fullmodel.verify_policies(default, strict))

    def test_all_three_mode_boundaries_are_required_and_exact(self):
        records = {phase: policy(True) for phase in ("set", "before", "after")}
        self.assertEqual(fullmodel.verify_mode_policies(records, True), policy(True))
        for phase in records:
            with self.subTest(phase=phase):
                missing = dict(records)
                del missing[phase]
                with self.assertRaises(ValueError):
                    fullmodel.verify_mode_policies(missing, True)
                changed = {key: dict(value) for key, value in records.items()}
                changed[phase]["FLA_DISABLE_BACKEND_DISPATCH"] = "1"
                with self.assertRaises(ValueError):
                    fullmodel.verify_mode_policies(changed, True)
        with self.assertRaises(ValueError):
            fullmodel.verify_mode_policies({**records, "extra": policy(True)}, True)

    def test_wrong_effective_fill_refuses(self):
        value = policy(True)
        value["effective_fill"] = False
        with self.assertRaises(ValueError):
            fullmodel.verify_policies(policy(), value)

    def test_other_policy_field_change_refuses(self):
        value = policy(True)
        value["fill_uninitialized_memory"] = False
        value["effective_fill"] = False
        with self.assertRaises(ValueError):
            fullmodel.verify_policies(policy(), value)

    def test_absent_inductor_stays_absent(self):
        torch = types.SimpleNamespace(
            are_deterministic_algorithms_enabled=lambda: True,
            is_deterministic_algorithms_warn_only_enabled=lambda: False,
            utils=types.SimpleNamespace(
                deterministic=types.SimpleNamespace(fill_uninitialized_memory=True)
            ),
        )
        with patch.dict(sys.modules, {"torch._inductor.config": None}):
            observed = fullmodel.policy(torch)
            self.assertFalse(observed["inductor_present"])
            self.assertIsNone(observed["inductor_deterministic"])

    def test_unknown_installer_child_refuses_before_output_creation(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(
                installer,
                "verify_payload",
                return_value={
                    "ticket": "T-039",
                    "purpose": "isolated-official-CUDA13-SDPA",
                },
            ),
        ):
            output = Path(directory) / "output"
            with self.assertRaises(ValueError):
                installer.execute(
                    directory, "artificial", output, child_script="unknown.py"
                )
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()

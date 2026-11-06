"""T039 installer ordering with injected subprocesses; no runtime installation."""

import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_isolated_install as installer


class InstallerTests(unittest.TestCase):
    def test_closed_withoutpip_commands(self):
        commands = installer.install_commands("parent-python", "new-venv", "wheels.txt")
        self.assertEqual(
            commands["create"],
            ["parent-python", "-I", "-m", "venv", "--without-pip", "new-venv"],
        )
        self.assertEqual(
            commands["install"][:8],
            [
                "parent-python",
                "-I",
                "-m",
                "pip",
                "--python",
                "new-venv/bin/python",
                "--isolated",
                "install",
            ],
        )
        for flag in [
            "--no-deps",
            "--no-index",
            "--no-cache-dir",
            "--no-compile",
            "--require-hashes",
        ]:
            self.assertIn(flag, commands["install"])
        self.assertEqual(commands["check"][-1], "check")

    def test_real_stdlib_bootstrap_isolated_and_literal_arguments(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "observe.py").write_text(
                "import json,sys;print(json.dumps({'isolated':sys.flags.isolated,'path':sys.path,'args':sys.argv[1:]}))\n"
            )
            argv = installer.bootstrap_command(
                sys.executable,
                root,
                "observe.py",
                ["literal;no-shell", "--value", "a b"],
            )
            result = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                check=True,
                env=installer.isolated.child_environment(os.environ),
            )
            observed = json.loads(result.stdout)
            self.assertEqual(observed["isolated"], 1)
            self.assertEqual(observed["path"][0], str(root))
            self.assertEqual(observed["args"], ["literal;no-shell", "--value", "a b"])

    def case(
        self,
        fail_hook=False,
        fail_install=False,
        fail_check=False,
        missing_child=False,
        child_stderr="",
        fail_child=False,
        startup_kind="explicit_absence",
    ):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        bundle = root / "bundle"
        bundle.mkdir()
        packages = {
            n: {"filename": n + ".whl", "sha256": "a" * 64} for n in ("first", "last")
        }
        (bundle / "closure.json").write_text(json.dumps({"packages": packages}))
        (bundle / "requirements.txt").write_text("fixture==1\n")
        events = []

        def download(spec, directory):
            events.append("download:" + spec["filename"])
            return Path(directory) / spec["filename"]

        def verify(path, spec):
            events.append("verify:" + spec["filename"])
            return {"fixture": spec["filename"]}

        def startup(refs):
            events.append("all-startup")
            self.assertEqual(set(refs), set(packages))
            if fail_hook:
                raise ValueError("unknown hook")
            return {}

        def installed(site, refs):
            events.append("installed-startup")
            return {}

        def run(argv, **kwargs):
            step = (
                "create"
                if "venv" in argv
                else "install"
                if "install" in argv
                else "check"
                if "check" in argv
                else "child"
            )
            events.append(step)
            self.assertNotIn("shell", kwargs)
            self.assertNotIn("LD_PRELOAD", kwargs["env"])
            if step == "child" and not missing_child:
                output = Path(argv[argv.index("--output") + 1])
                output.mkdir()
                (output / "summary.json").write_text(
                    json.dumps(
                        {
                            "complete": True,
                            "readiness_granted": False,
                            "classification": "non_reproduction_on_fixture",
                            "startup_kind": startup_kind,
                        }
                    )
                )
            fail = (
                (step == "install" and fail_install)
                or (step == "check" and fail_check)
                or (step == "child" and fail_child)
            )
            return types.SimpleNamespace(
                returncode=int(fail),
                stdout="No broken requirements found.\n" if step == "check" else "",
                stderr=child_stderr if step == "child" else "",
            )

        config = {"ticket": "T-039", "purpose": "isolated-official-CUDA13-SDPA"}
        with (
            patch.object(installer, "verify_payload", return_value=config),
            patch.object(installer, "validate_closure", return_value={}),
            patch.object(installer, "wheel_reference", side_effect=verify),
            patch.object(installer.isolated, "check_startup", side_effect=startup),
            patch.object(installer, "check_installed_startup", side_effect=installed),
        ):
            result = installer.execute(
                bundle, "pinned", root / "output", download=download, run=run
            )
        return result, events

    def test_all_wheel_hooks_checked_before_any_newvenv_process(self):
        result, events = self.case()
        self.assertTrue(result["complete"])
        self.assertEqual(
            events,
            [
                "download:first.whl",
                "verify:first.whl",
                "download:last.whl",
                "verify:last.whl",
                "all-startup",
                "create",
                "install",
                "installed-startup",
                "check",
                "child",
            ],
        )

    def test_unknown_hook_blocks_all_subprocesses(self):
        result, events = self.case(fail_hook=True)
        self.assertFalse(result["complete"])
        self.assertNotIn("create", events)

    def test_actual_child_startup_error_invalidates_complete_child(self):
        result, events = self.case(child_stderr="Error in sitecustomize\n")
        self.assertIn("child", events)
        self.assertFalse(result["complete"])
        self.assertIn("startup error", result["error"]["message"])

    def test_later_library_stderr_survives_actual_child_startup_check(self):
        result, _ = self.case(child_stderr="Profiler diagnostic\n")
        self.assertTrue(result["complete"])
        self.assertEqual(
            result["actual_child_startup_witness"]["later_stderr_preserved"],
            "Profiler diagnostic\n",
        )

    def test_failed_child_retains_separate_final_startup_witness(self):
        result, _ = self.case(
            fail_child=True,
            startup_kind="reviewed_early_failure",
            child_stderr=installer.startup.WARNING + "Traceback: component failed\n",
        )
        self.assertFalse(result["complete"])
        self.assertTrue(result["actual_child_startup_witness"]["accepted"])
        self.assertEqual(
            result["actual_child_startup_witness"]["later_stderr_preserved"],
            "Traceback: component failed\n",
        )
        self.assertIn("component-child", result["error"]["message"])

    def test_install_and_pip_check_failure_block_child(self):
        for option in ({"fail_install": True}, {"fail_check": True}):
            result, events = self.case(**option)
            self.assertFalse(result["complete"])
            self.assertNotIn("child", events)

    def test_zero_exit_missing_artifact_is_failure(self):
        result, _ = self.case(missing_child=True)
        self.assertFalse(result["complete"])

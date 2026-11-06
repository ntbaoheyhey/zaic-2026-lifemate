"""Synthetic startup sources and hooks with no customization execution."""

import errno
import importlib.machinery
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_provenance_probe as p
import v13_startup_evidence as startup


class StartupEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "lib/python3.13/sitecustomize.py"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"# artificial unexecuted customization\n")
        self.identity = {k: p.fingerprint(self.source)[k] for k in ("sha256", "bytes")}
        self.spec = importlib.machinery.ModuleSpec(
            "sitecustomize",
            importlib.machinery.SourceFileLoader("sitecustomize", str(self.source)),
            origin=str(self.source),
        )
        hook_source = self.root / "site-packages/_distutils_hack/__init__.py"
        hook_source.parent.mkdir(parents=True)
        hook_source.write_bytes(b"# artificial finder definition\n")
        module = types.ModuleType("_distutils_hack")
        module.__file__ = str(hook_source)
        module.__spec__ = importlib.machinery.ModuleSpec(
            "_distutils_hack", None, origin=str(hook_source)
        )
        module.DistutilsMetaFinder = type(
            "DistutilsMetaFinder", (), {"__module__": "_distutils_hack"}
        )
        module.DISTUTILS_FINDER = module.DistutilsMetaFinder()
        self.modules = {"_distutils_hack": module}
        self.hooks = [
            module.DISTUTILS_FINDER,
            importlib.machinery.BuiltinImporter,
            importlib.machinery.FrozenImporter,
            importlib.machinery.PathFinder,
        ]
        self.hook_identity = {
            k: p.fingerprint(hook_source)[k] for k in ("sha256", "bytes")
        }
        self.resolved = {"sitecustomize": self.spec, "wrapt": None}
        self.pip = {"returncode": 0, "stderr": startup.WARNING}

    def observe(self, **kwargs):
        with patch.object(startup, "SETUPTOOLS_SOURCE", self.hook_identity):
            return startup.observe(
                self.pip,
                modules=self.modules,
                hooks=self.hooks,
                resolver=self.resolved.get,
                base_prefix=self.root,
                expected_source=self.identity,
                **kwargs,
            )

    def test_absent_and_exact_early_failure_with_separate_witnesses(self):
        result = self.observe()
        self.assertTrue(result["accepted"], result)
        self.assertTrue(result["earlier_process_witness"]["not_actual_child_stderr"])
        self.assertEqual(result["kind"], "reviewed_early_failure")
        actual = startup.validate_child_stderr(
            {"startup_kind": result["kind"]}, startup.WARNING
        )
        self.assertEqual(actual["process"], "component-child")
        self.resolved["sitecustomize"] = None
        self.pip["stderr"] = ""
        result = self.observe()
        self.assertTrue(result["accepted"], result)
        self.assertEqual(result["kind"], "explicit_absence")
        self.assertTrue(
            startup.validate_child_stderr({"startup_kind": result["kind"]}, "")[
                "accepted"
            ]
        )

    def test_unknown_customization_and_runtime_states_refuse(self):
        for failure in (
            "source",
            "spec",
            "path",
            "wrapt_module",
            "wrapt_resolvable",
            "customization_loaded",
            "hook",
            "duplicate",
            "missing",
            "warning",
            "stderr_after",
        ):
            with self.subTest(failure=failure):
                case = StartupEvidenceTests()
                case.setUp()
                self.addCleanup(case.doCleanups)
                if failure == "source":
                    case.source.write_text("changed\n")
                elif failure == "spec":
                    case.spec.name = "unexpected"
                elif failure == "path":
                    case.spec.origin = str(case.root / "unknown.py")
                elif failure == "wrapt_module":
                    case.modules["wrapt"] = types.ModuleType("wrapt")
                elif failure == "wrapt_resolvable":
                    case.resolved["wrapt"] = importlib.machinery.ModuleSpec(
                        "wrapt", None
                    )
                elif failure == "customization_loaded":
                    case.modules["sitecustomize"] = types.ModuleType("sitecustomize")
                elif failure == "hook":
                    case.hooks.append(object())
                elif failure == "duplicate":
                    case.hooks.append(case.hooks[0])
                elif failure == "missing":
                    case.hooks.pop()
                elif failure == "warning":
                    case.pip["stderr"] = "unrelated failure\n"
                else:
                    with self.assertRaises(ValueError):
                        startup.validate_child_stderr(
                            {"startup_kind": "reviewed_early_failure"}, "different\n"
                        )
                    continue
                result = case.observe()
                self.assertFalse(result["accepted"])
                self.assertTrue(result["errors"])

    def test_hook_failure_preserves_all_later_hook_observations(self):
        self.hooks.insert(0, object())
        result = self.observe()
        self.assertFalse(result["accepted"])
        self.assertEqual(len(result["hooks"]), 5)
        self.assertEqual(sum(x["accepted"] for x in result["hooks"]), 4)

    def test_corrupted_known_hook_keeps_later_importers(self):
        Path(self.modules["_distutils_hack"].__file__).write_text("corrupted\n")
        result = self.observe()
        self.assertFalse(result["accepted"])
        self.assertEqual(len(result["hooks"]), 4)
        self.assertEqual(sum(x["accepted"] for x in result["hooks"]), 3)

    def test_finder_method_origin_spoof_refuses_before_resolution(self):
        def rogue(self, fullname, path=None, target=None):
            return None

        self.modules["_distutils_hack"].DistutilsMetaFinder.find_spec = rogue
        result = self.observe()
        self.assertFalse(result["accepted"])
        self.assertEqual(len(result["hooks"]), 4)
        self.assertNotIn("sitecustomize_spec", result)

    def test_later_profiler_stderr_is_preserved_with_one_startup_prefix(self):
        diagnostic = "Profiler warning: observer overhead\n"
        result = startup.validate_child_stderr(
            {"startup_kind": "reviewed_early_failure"}, startup.WARNING + diagnostic
        )
        self.assertEqual(result["later_stderr_preserved"], diagnostic)
        result = startup.validate_child_stderr(
            {"startup_kind": "explicit_absence"}, diagnostic
        )
        self.assertEqual(result["later_stderr_preserved"], diagnostic)
        for text in (startup.WARNING * 2, startup.WARNING + "Error in usercustomize\n"):
            with self.assertRaises(ValueError):
                startup.validate_child_stderr(
                    {"startup_kind": "reviewed_early_failure"}, text
                )

    def test_resolver_exception_and_final_source_drift_remain_visible(self):
        before = self.observe()
        self.assertTrue(before["accepted"])
        self.source.write_text("changed later\n")
        after = self.observe(previous=before)
        self.assertFalse(after["accepted"])
        self.assertTrue(
            any(
                x["boundary"] == "previous" and not x["same_file"]
                for x in after["final_rechecks"]
            )
        )
        with patch.object(startup, "SETUPTOOLS_SOURCE", self.hook_identity):
            result = startup.observe(
                self.pip,
                modules=self.modules,
                hooks=self.hooks,
                resolver=lambda name: (_ for _ in ()).throw(ValueError("resolver")),
                base_prefix=self.root,
                expected_source=self.identity,
            )
        self.assertFalse(result["accepted"])
        self.assertEqual(result["errors"][0]["message"], "resolver")

    def make_symlink(self):
        referent = self.root / "configuration/sitecustomize.py"
        referent.parent.mkdir()
        self.source.rename(referent)
        self.source.symlink_to(referent)
        return referent

    def test_regular_and_symlink_paths_bind_alias_referent_and_lexical_cache(self):
        regular = self.observe()
        self.assertTrue(regular["accepted"], regular)
        referent = self.make_symlink()
        lexical_cache = Path(importlib.util.cache_from_source(str(self.source)))
        lexical_cache.parent.mkdir()
        lexical_cache.write_bytes(b"artificial candidate only")
        result = self.observe()
        self.assertTrue(result["accepted"], result)
        self.assertEqual(result["source"]["kind"], "symlink")
        self.assertEqual(result["source"]["resolved_path"], str(referent))
        self.assertIn(str(self.source), result["tracked"])
        self.assertIn(str(referent), result["tracked"])
        self.assertEqual(result["cache"]["path"], str(lexical_cache))
        self.assertNotEqual(
            result["cache"]["path"], importlib.util.cache_from_source(str(referent))
        )
        self.assertTrue(result["cache"]["selection_not_execution_history"])
        after = self.observe(previous=result)
        self.assertTrue(after["accepted"], after)

    def test_same_bytes_late_retarget_and_link_identity_change_refuse(self):
        referent = self.make_symlink()
        before = self.observe()
        self.assertTrue(before["accepted"])
        alternate = referent.with_name("other.py")
        alternate.write_bytes(referent.read_bytes())
        self.source.unlink()
        self.source.symlink_to(alternate)
        after = self.observe(previous={"tracked": before["tracked"]})
        self.assertFalse(after["accepted"])
        failed = [x for x in after["final_rechecks"] if not x["same_file"]]
        self.assertEqual([x["path"] for x in failed], [str(self.source)])
        self.assertTrue(all(x["boundary"] == "previous" for x in failed))
        before = self.observe()
        self.source.unlink()
        self.source.symlink_to("../../configuration/other.py")
        after = self.observe(previous=before)
        self.assertFalse(after["accepted"])
        self.assertEqual(after["source"]["resolved_path"], str(alternate))

    def test_path_loader_and_source_refusals_preserve_independent_evidence(self):
        for failure in (
            "origin",
            "loader_type",
            "loader_name",
            "loader_path",
            "spec_name",
            "missing",
            "loop",
            "directory",
            "oversized",
            "mutated",
            "unreadable",
            "resolvable_wrapt",
            "wrong_warning",
            "cache_oversized",
        ):
            with self.subTest(failure=failure):
                case = StartupEvidenceTests()
                case.setUp()
                self.addCleanup(case.doCleanups)
                alternate = case.root / "alternate.py"
                alternate.write_bytes(case.source.read_bytes())
                if failure == "origin":
                    case.spec.origin = str(alternate)
                elif failure == "loader_type":

                    class UnknownLoader:
                        def __getattribute__(self, name):
                            raise AssertionError("Unknown loader was invoked")

                    loader = UnknownLoader()
                    object.__setattr__(loader, "name", "sitecustomize")
                    object.__setattr__(loader, "path", str(case.source))
                    case.spec.loader = loader
                elif failure == "loader_name":
                    case.spec.loader.name = "other"
                elif failure == "loader_path":
                    case.spec.loader.path = str(alternate)
                elif failure == "spec_name":
                    case.spec.name = "other"
                elif failure in ("missing", "loop", "directory"):
                    case.source.unlink()
                    if failure == "directory":
                        case.source.mkdir()
                    else:
                        case.source.symlink_to(
                            case.source
                            if failure == "loop"
                            else alternate.with_name("absent.py")
                        )
                elif failure == "oversized":
                    case.source.write_bytes(b"x" * 4097)
                elif failure == "mutated":
                    case.source.write_bytes(b"changed")
                elif failure == "resolvable_wrapt":
                    case.resolved["wrapt"] = importlib.machinery.ModuleSpec(
                        "wrapt", None
                    )
                elif failure == "wrong_warning":
                    case.pip["stderr"] = "other"
                elif failure == "cache_oversized":
                    cache = Path(importlib.util.cache_from_source(str(case.source)))
                    cache.parent.mkdir()
                    cache.write_bytes(b"x" * 1048577)

                original_open = Path.open

                def controlled_open(
                    path,
                    *args,
                    failure=failure,
                    case=case,
                    original_open=original_open,
                    **kwargs,
                ):
                    if failure == "unreadable" and path == case.source:
                        raise PermissionError(
                            errno.EACCES, "Artificial unreadable source"
                        )
                    return original_open(path, *args, **kwargs)

                with patch.object(Path, "open", controlled_open):
                    result = case.observe()
                self.assertFalse(result["accepted"], failure)
                self.assertEqual(
                    set(result["paths"]), {"selected", "expected", "loader"}
                )
                self.assertIn("loader_name", result["sitecustomize_spec"])
                self.assertIn("loader_path", result["sitecustomize_spec"])
                self.assertIn("source", result)
                self.assertIn("cache", result)
                self.assertTrue(result["final_rechecks"])
                self.assertEqual(sum(x["accepted"] for x in result["hooks"]), 4)
                if failure in (
                    "origin",
                    "loader_type",
                    "loader_name",
                    "loader_path",
                    "spec_name",
                    "resolvable_wrapt",
                    "wrong_warning",
                ):
                    self.assertEqual(
                        result["source"]["sha256"], case.identity["sha256"]
                    )

    def test_missing_and_non_string_loader_fields_keep_selected_source(self):
        for value in (None, 7, object(), "x" * 4097):
            with self.subTest(value_type=type(value).__name__):
                self.spec.loader.path = value
                result = self.observe()
                self.assertFalse(result["accepted"])
                self.assertEqual(result["source"]["sha256"], self.identity["sha256"])
                self.assertEqual(result["paths"]["expected"]["status"], "ok")
                self.assertTrue(any(x["boundary"] == "cache" for x in result["errors"]))

    def test_cache_appearance_and_byte_changes_are_rechecked(self):
        before = self.observe()
        cache = Path(before["cache"]["path"])
        cache.parent.mkdir()
        cache.write_bytes(b"candidate")
        after = self.observe(previous=before)
        self.assertFalse(after["accepted"])
        before = self.observe()
        cache.write_bytes(b"different")
        after = self.observe(previous=before)
        self.assertFalse(after["accepted"])
        self.assertTrue(
            any(
                x["path"] == str(cache) and not x["same_file"]
                for x in after["final_rechecks"]
            )
        )

"""Artificial source and module fixtures for passive construction capture."""

import functools
import hashlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_cuda_construction as construction

BUILD_SOURCE = """@functools.lru_cache()
def platform_key():
    return 'artificial-platform'

def compile_module_from_src(src, name, library_dirs=None, include_dirs=None,
                            libraries=None, ccflags=None):
    platform_key()
    if failure is not None:
        raise failure
    return extension
"""
DRIVER_SOURCE = """class CudaUtils:
    def __new__(cls):
        if not hasattr(cls, 'instance'):
            cls.instance = super().__new__(cls)
        return cls.instance

    def __init__(self):
        self.module = compile_module_from_src(
            src='artificial source', name='cuda_utils', include_dirs=include_dirs)
"""


class ConstructionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.modules = {}
        self.pins = {}
        self.build = self.define(
            "triton/runtime/build.py",
            BUILD_SOURCE,
            {
                "functools": functools,
                "failure": None,
                "extension": types.ModuleType("cuda_utils"),
            },
        )
        self.driver = self.define(
            "triton/backends/nvidia/driver.py",
            DRIVER_SOURCE,
            {
                "compile_module_from_src": self.build.compile_module_from_src,
                "include_dirs": ["artificial include"],
            },
        )
        self.define("triton/runtime/cache.py", "", {})
        self.witness = construction.ConstructionWitness(
            self.root,
            self.pins,
            self.root / "events.jsonl",
            modules=self.modules,
        )
        self.addCleanup(self.restore_callback)

    def restore_callback(self):
        if self.witness.installed:
            self.witness.stop()

    def define(self, member, source, values):
        path = self.root / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        self.pins[member] = {
            "sha256": hashlib.sha256(source.encode()).hexdigest(),
            "bytes": len(source.encode()),
        }
        name = member.removesuffix(".py").replace("/", ".")
        module = types.ModuleType(name)
        module.__file__ = str(path)
        vars(module).update(values)
        exec(compile(source, str(path), "exec"), vars(module))  # noqa: S102
        self.modules[name] = module
        return module

    def run_constructor(self):
        self.witness.start()
        try:
            return self.driver.CudaUtils()
        finally:
            self.witness.stop()

    def test_preserves_live_arguments_returns_and_nested_calls(self):
        function = self.build.compile_module_from_src
        instance = self.run_constructor()
        self.assertIs(self.build.compile_module_from_src, function)
        self.assertIs(instance.module, self.build.extension)
        self.assertIsNone(sys.getprofile())
        self.assertFalse(self.witness.errors)
        self.assertFalse(self.witness.active_frames)
        self.assertTrue(self.witness.restored)
        events = self.witness.events
        self.assertTrue(all(row["accepted"] for row in events))
        rows = [row for row in events if row["function"] == "compile_module_from_src"]
        self.assertEqual([row["event"] for row in rows], ["call", "return"])
        self.assertIs(
            self.witness.live[rows[0]["index"]]["locals"]["include_dirs"],
            self.driver.include_dirs,
        )
        self.assertIs(
            self.witness.live[rows[1]["index"]]["result"], self.build.extension
        )
        self.assertEqual(rows[1]["call_index"], rows[0]["index"])
        self.assertEqual(
            events[rows[0]["parent_call"]]["function"], "CudaUtils.__init__"
        )
        recorded = [
            json.loads(line) for line in self.witness.journal.read_text().splitlines()
        ]
        self.assertEqual(recorded, events)

    def test_exception_identity_and_return_none_ambiguity(self):
        failure = RuntimeError("artificial build failure")
        self.build.failure = failure
        with self.assertRaises(RuntimeError) as caught:
            self.run_constructor()
        self.assertIs(caught.exception, failure)
        self.assertFalse(self.witness.errors)
        returns = [
            row
            for row in self.witness.events
            if row["event"] == "return" and row["function"] == "compile_module_from_src"
        ]
        self.assertEqual(len(returns), 1)
        self.assertIsNone(returns[0]["result"])
        self.assertTrue(returns[0]["return_none_ambiguous"])

    def test_observer_failure_preserves_result_and_raw_events(self):
        with patch.object(
            self.witness, "bind_frame", side_effect=ValueError("observer failure")
        ):
            instance = self.run_constructor()
        self.assertIs(instance.module, self.build.extension)
        self.assertTrue(self.witness.errors)
        self.assertTrue(self.witness.events)
        self.assertTrue(all("error" in row for row in self.witness.events))

    def test_foreign_registry_globals_and_callable_substitution_refuse(self):
        for mode in ("registry", "callable"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                original = self.modules["triton.runtime.build"]
                function = self.build.compile_module_from_src
                witness = construction.ConstructionWitness(
                    self.root,
                    self.pins,
                    Path(directory) / "events.jsonl",
                    modules=self.modules,
                )
                if mode == "registry":
                    self.modules["triton.runtime.build"] = types.ModuleType(
                        "triton.runtime.build"
                    )
                else:
                    self.build.compile_module_from_src = lambda *args, **kwargs: None
                witness.start()
                try:
                    self.driver.CudaUtils()
                finally:
                    witness.stop()
                    self.modules["triton.runtime.build"] = original
                    self.build.compile_module_from_src = function
                self.assertTrue(witness.errors)
                self.assertTrue(any(not row["accepted"] for row in witness.events))

    def test_source_change_and_missing_inventory_refuse_before_start(self):
        path = self.root / "triton/runtime/build.py"
        path.write_text(BUILD_SOURCE + "\n")
        with self.assertRaisesRegex(ValueError, "source bytes"):
            self.witness.start()
        self.assertIsNone(sys.getprofile())
        path.write_text(BUILD_SOURCE)
        del self.witness.source_pins["triton/runtime/cache.py"]
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.witness.start()

    def test_existing_callback_and_inactive_stop_preserve_callback(self):
        callback = lambda *args: None
        sys.setprofile(callback)
        try:
            with self.assertRaisesRegex(ValueError, "Existing"):
                self.witness.start()
            with self.assertRaisesRegex(ValueError, "inactive"):
                self.witness.stop()
            self.assertIs(sys.getprofile(), callback)
        finally:
            sys.setprofile(None)

    def test_changed_callback_is_recorded_and_restored(self):
        self.witness.start()
        sys.setprofile(lambda *args: None)
        self.witness.stop()
        self.assertIsNone(sys.getprofile())
        self.assertTrue(self.witness.errors)

    def test_journal_is_never_overwritten_and_second_start_refuses(self):
        self.witness.journal.write_text("retained")
        with self.assertRaises(FileExistsError):
            self.witness.start()
        self.assertEqual(self.witness.journal.read_text(), "retained")
        self.witness.journal.unlink()
        self.run_constructor()
        with self.assertRaisesRegex(ValueError, "already"):
            self.witness.start()

    def test_file_identity_detects_replacement(self):
        path = self.root / "artificial.so"
        path.write_bytes(b"artificial extension")
        before = construction.file_identity(path)
        other = self.root / "replacement.so"
        other.write_bytes(path.read_bytes())
        other.replace(path)
        after = construction.file_identity(path)
        self.assertEqual(before["sha256"], after["sha256"])
        self.assertNotEqual(before["inode"], after["inode"])


if __name__ == "__main__":
    unittest.main()

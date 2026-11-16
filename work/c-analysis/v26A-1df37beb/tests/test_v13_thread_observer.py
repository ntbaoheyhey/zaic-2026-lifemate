"""Thread transport regressions including real native-created Python workers."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import random
import subprocess
import sys
import sysconfig
import tempfile
import threading
import types
import unittest
from pathlib import Path
from typing import ClassVar

import v13_thread_observer as observer

SOURCE = """
def inner(value):
    return value * 2

def outer(value):
    state.append(value)
    return inner(value) + random.randrange(100)

def fail(error):
    raise error

def waiting(ready, release):
    ready.set()
    if not release.wait(10):
        raise RuntimeError("fixture release timeout")
    return inner(7)

def recursive(value):
    if value:
        return recursive(value - 1) + 1
    return 0
"""

NATIVE_SOURCE = r"""
#include <Python.h>
#include <pythread.h>
static void run_callback(void *pointer) {
    PyGILState_STATE state = PyGILState_Ensure();
    PyObject *callback = (PyObject *)pointer;
    PyObject *result = PyObject_CallNoArgs(callback);
    if (result == NULL) PyErr_WriteUnraisable(callback);
    Py_XDECREF(result);
    Py_DECREF(callback);
    PyGILState_Release(state);
}
static PyObject *start(PyObject *self, PyObject *callback) {
    Py_INCREF(callback);
    unsigned long identity = PyThread_start_new_thread(run_callback, callback);
    if (identity == PYTHREAD_INVALID_THREAD_ID) {
        Py_DECREF(callback);
        return PyErr_Format(PyExc_RuntimeError, "native thread creation failed");
    }
    return PyLong_FromUnsignedLong(identity);
}
static PyMethodDef methods[] = {{"start", start, METH_O, NULL}, {NULL, NULL, 0, NULL}};
static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "t050_native", NULL, -1, methods};
PyMODINIT_FUNC PyInit_t050_native(void) { return PyModule_Create(&module); }
"""


class FixtureWitness(observer.ThreadWitness):
    calls: ClassVar[dict] = {
        "fixture.py": ("outer", "inner", "fail", "waiting", "recursive")
    }
    local_names = ("value", "error", "ready", "release")


@unittest.skipUnless(sys.version_info[:2] == (3, 13), "reviewed CPython 3.13 transport")
class ThreadObserverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native_directory = tempfile.TemporaryDirectory()
        root = Path(cls.native_directory.name)
        source = root / "native.c"
        source.write_text(NATIVE_SOURCE)
        target = root / ("t050_native" + sysconfig.get_config_var("EXT_SUFFIX"))
        flags = ["-shared", "-fPIC", "-pthread"]
        if sys.platform == "darwin":
            flags = ["-bundle", "-undefined", "dynamic_lookup"]
        result = subprocess.run(
            [
                "cc",
                *flags,
                "-I" + sysconfig.get_path("include"),
                str(source),
                "-o",
                str(target),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        cls.native_build = {"stdout": result.stdout, "stderr": result.stderr}
        spec = importlib.util.spec_from_file_location("t050_native", target)
        cls.native = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.native)

    @classmethod
    def tearDownClass(cls):
        cls.native_directory.cleanup()

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name).resolve()
        path = self.root / "fixture.py"
        path.write_text(SOURCE)
        self.module = types.ModuleType("fixture")
        self.module.__file__ = str(path)
        self.module.state = []
        self.module.random = random.Random(991)
        exec(compile(SOURCE, str(path), "exec"), vars(self.module))  # noqa: S102
        pins = {
            "fixture.py": {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": path.stat().st_size,
            }
        }
        self.witness = FixtureWitness(
            self.root,
            pins,
            self.root / "events.jsonl",
            modules={"fixture": self.module},
        )

    def tearDown(self):
        if self.witness.installed:
            monitor = sys.monitoring
            monitor.set_events(self.witness.tool_id, 0)
            self.witness.remove_owned_callbacks()
            monitor.free_tool_id(self.witness.tool_id)
            self.witness.stream.close()
        self.directory.cleanup()

    def finish(self):
        self.witness.stop()
        raw = [
            json.loads(line) for line in self.witness.journal.read_text().splitlines()
        ]
        self.assertEqual(raw, self.witness.events)
        self.assertFalse(self.witness.errors)
        self.assertIsNone(sys.monitoring.get_tool(self.witness.tool_id))
        return raw

    def test_control_parity_and_nested_recursion(self):
        functions = [
            (function, function.__code__, function.__globals__)
            for function in (self.module.outer, self.module.inner)
        ]
        random_state = self.module.random.getstate()
        control = self.module.outer(8)
        control_rng = self.module.random.getstate()
        control_state = list(self.module.state)
        self.module.random.setstate(random_state)
        self.module.state.clear()
        self.witness.start()
        actual = self.module.outer(8)
        self.assertEqual(self.module.recursive(3), 3)
        events = self.finish()
        self.assertEqual(
            (actual, self.module.random.getstate(), self.module.state),
            (control, control_rng, control_state),
        )
        self.assertEqual(len(events), 12)
        for function, code, namespace in functions:
            self.assertIs(function.__code__, code)
            self.assertIs(function.__globals__, namespace)

    def test_original_exception_identity(self):
        error = RuntimeError("original", 23)
        self.witness.start()
        with self.assertRaises(RuntimeError) as caught:
            self.module.fail(error)
        self.assertIs(caught.exception, error)
        events = self.finish()
        self.assertEqual([row["event"] for row in events], ["call", "unwind"])
        self.assertIs(self.witness.live[1]["exception"], error)
        self.assertEqual(events[1]["exception"]["arguments"], ["original", 23])

    def test_existing_and_late_python_and_native_workers(self):
        workers = []
        handles = []
        outcomes = []
        failures = []

        def create(native):
            ready, release, done = (
                threading.Event(),
                threading.Event(),
                threading.Event(),
            )

            def body():
                ready.set()
                try:
                    if not release.wait(10):
                        raise RuntimeError("fixture release timeout")
                    outcomes.append(self.module.inner(11))
                except BaseException as error:  # noqa: BLE001 - retain worker failure
                    failures.append(error)
                finally:
                    done.set()

            if native:
                self.native.start(body)
            else:
                handle = threading.Thread(target=body)
                handles.append(handle)
                handle.start()
            self.assertTrue(ready.wait(10))
            workers.append((release, done))

        for native in (False, True):
            create(native)
        self.witness.start()
        for native in (False, True):
            create(native)
        for release, done in workers:
            release.set()
            self.assertTrue(done.wait(10))
        for handle in handles:
            handle.join(10)
            self.assertFalse(handle.is_alive())
        events = self.finish()
        self.assertFalse(failures)
        self.assertEqual(outcomes, [22] * 4)
        self.assertEqual(len(events), 8)
        self.assertEqual(len({row["thread_token"] for row in events}), 4)

    def test_interleaved_threads_preserve_ownership(self):
        ready = [threading.Event(), threading.Event()]
        release = [threading.Event(), threading.Event()]
        values = []
        self.witness.start()
        workers = [
            threading.Thread(
                target=lambda index=index: values.append(
                    self.module.waiting(ready[index], release[index])
                )
            )
            for index in range(2)
        ]
        for index, worker in enumerate(workers):
            worker.start()
            self.assertTrue(ready[index].wait(10))
        for index in (1, 0):
            release[index].set()
            workers[index].join(10)
            self.assertFalse(workers[index].is_alive())
        events = self.finish()
        self.assertEqual(values, [14, 14])
        self.assertEqual(events[0]["event"], "call")
        self.assertEqual(events[1]["event"], "call")
        self.assertNotEqual(events[0]["thread_token"], events[1]["thread_token"])
        observer.validate_order(events)

    def test_other_instrumentation_is_preserved(self):
        monitor = sys.monitoring
        other = next(number for number in range(6) if monitor.get_tool(number) is None)
        seen = []

        def callback(code, offset):
            if code is self.module.inner.__code__:
                seen.append("monitor")

        def profile(frame, event, value):
            if frame.f_code is self.module.inner.__code__:
                seen.append("profile-" + event)

        def trace(frame, event, value):
            if frame.f_code is self.module.inner.__code__:
                seen.append("trace-" + event)
            return trace

        previous_profile, previous_trace = sys.getprofile(), sys.gettrace()
        monitor.use_tool_id(other, "existing-owner")
        monitor.register_callback(other, monitor.events.PY_START, callback)
        monitor.set_events(other, monitor.events.PY_START)
        try:
            sys.setprofile(profile)
            sys.settrace(trace)
            self.witness.start()
            self.module.inner(2)
            self.finish()
            self.assertIs(sys.getprofile(), profile)
            self.assertIs(sys.gettrace(), trace)
            self.assertEqual(monitor.get_tool(other), "existing-owner")
            self.assertIs(
                monitor.register_callback(other, monitor.events.PY_START, callback),
                callback,
            )
            self.assertIn("monitor", seen)
            self.assertIn("profile-return", seen)
            self.assertIn("trace-return", seen)
        finally:
            sys.setprofile(previous_profile)
            sys.settrace(previous_trace)
            monitor.set_events(other, 0)
            monitor.register_callback(other, monitor.events.PY_START, None)
            monitor.free_tool_id(other)

    def test_callback_substitution_refused_and_preserved(self):
        self.witness.start()
        event = sys.monitoring.events.PY_START
        foreign = lambda *arguments: None
        sys.monitoring.register_callback(self.witness.tool_id, event, foreign)
        with self.assertRaisesRegex(ValueError, "substituted"):
            self.witness.check_callback()
        self.assertIs(
            sys.monitoring.register_callback(
                self.witness.tool_id, event, self.witness.callbacks[event]
            ),
            foreign,
        )
        self.finish()

    def test_changed_source_refused(self):
        self.witness.start()
        self.module.inner(1)
        (self.root / "fixture.py").write_text(SOURCE + "\n# changed\n")
        with self.assertRaisesRegex(ValueError, "source bytes differ"):
            self.witness.stop()
        self.assertIsNone(sys.monitoring.get_tool(self.witness.tool_id))

    def test_capture_failure_preserves_caller_and_retains_raw_events(self):
        error = RuntimeError("original during journal failure")
        self.witness.start()
        self.witness.stream.close()
        self.assertEqual(self.module.inner(9), 18)
        with self.assertRaises(RuntimeError) as caught:
            self.module.fail(error)
        self.assertIs(caught.exception, error)
        with self.assertRaisesRegex(ValueError, "retained capture errors"):
            self.witness.stop()
        self.assertEqual(len(self.witness.events), 4)
        self.assertEqual(len(self.witness.errors), 4)
        self.assertIs(self.witness.live[3]["exception"], error)

    def test_all_monitoring_slots_owned(self):
        monitor = sys.monitoring
        claimed = []
        try:
            for number in range(6):
                if monitor.get_tool(number) is None:
                    monitor.use_tool_id(number, "occupied")
                    claimed.append(number)
            with self.assertRaisesRegex(ValueError, "already owned"):
                self.witness.start()
            for number in claimed:
                self.assertEqual(monitor.get_tool(number), "occupied")
        finally:
            for number in claimed:
                monitor.free_tool_id(number)

    def test_orphan_callback_preserved_before_installation(self):
        monitor = sys.monitoring
        number = max(number for number in range(6) if monitor.get_tool(number) is None)
        foreign = lambda *arguments: None
        event = monitor.events.PY_RETURN
        monitor.register_callback(number, event, foreign)
        try:
            with self.assertRaisesRegex(ValueError, "retains a callback"):
                self.witness.start()
            self.assertIsNone(monitor.get_tool(number))
            self.assertIs(monitor.register_callback(number, event, None), foreign)
        finally:
            monitor.register_callback(number, event, None)

    def test_active_worker_installation_refused(self):
        ready, release = threading.Event(), threading.Event()
        worker = threading.Thread(target=self.module.waiting, args=(ready, release))
        worker.start()
        self.assertTrue(ready.wait(10))
        try:
            with self.assertRaisesRegex(ValueError, "active before observation"):
                self.witness.start()
            self.assertIsNone(sys.monitoring.get_tool(self.witness.tool_id))
        finally:
            release.set()
            worker.join(10)

    def test_active_worker_teardown_refused(self):
        ready, release = threading.Event(), threading.Event()
        self.witness.start()
        worker = threading.Thread(target=self.module.waiting, args=(ready, release))
        worker.start()
        self.assertTrue(ready.wait(10))
        try:
            with self.assertRaisesRegex(ValueError, "during selected construction"):
                self.witness.stop()
        finally:
            release.set()
            worker.join(10)
        self.finish()

    def test_malformed_journal_refusals(self):
        self.witness.start()
        self.module.outer(7)
        original = self.finish()
        mutations = []
        for field, value in (
            ("thread_token", 9),
            ("thread_id", 1),
            ("native_thread_id", 1),
            ("call_index", 0),
            ("frame_id", 1),
            ("code_id", 1),
            ("globals_id", 1),
            ("function", "wrong"),
            ("member", "wrong"),
        ):
            changed = copy.deepcopy(original)
            changed[2][field] = value
            mutations.append(changed)
        for field, value in (
            ("parent_call", None),
            ("index", 10),
            ("accepted", False),
            ("parent_call", False),
            ("index", True),
        ):
            changed = copy.deepcopy(original)
            changed[1][field] = value
            mutations.append(changed)
        mutations.extend(
            [
                original[:-1],
                original[1:],
                original + [original[-1]],
                [original[0], original[2], original[1], original[3]],
            ]
        )
        self.malformed_journals = mutations
        for index, changed in enumerate(mutations):
            with self.subTest(index=index), self.assertRaises(ValueError):
                observer.validate_order(changed)


if __name__ == "__main__":
    unittest.main()

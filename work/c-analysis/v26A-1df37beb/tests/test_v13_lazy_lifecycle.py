"""Observe real source exceptions and refuse fabricated lazy success."""

from __future__ import annotations

import copy
import functools
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_cuda_construction as construction
import v13_lazy_lifecycle as lifecycle

SOURCE = """
def _raise_error(err, *args, **kwargs):
    raise copy.deepcopy(err)

class CompiledKernel:
    def _init_handles(self):
        if self.module is not None:
            return
        def raise_(err):
            cloned_err = copy.deepcopy(err)
            self._run = functools.partial(_raise_error, cloned_err)
            raise err
        device = driver.active.get_current_device()
        self._run = driver.active.launcher_cls(self.src, self.metadata)
        max_shared = max_shared_mem(device)
        if self.metadata.shared > max_shared:
            raise_(OutOfResources(self.metadata.shared, max_shared, "shared memory"))
        if hasattr(self.metadata, "tmem_size") and self.metadata.tmem_size is not None:
            max_tmem_size = 512
            if self.metadata.tmem_size > max_tmem_size:
                raise_(OutOfResources(self.metadata.tmem_size, max_tmem_size, "tensor memory"))
        if knobs.runtime.kernel_load_start_hook is not None:
            knobs.runtime.kernel_load_start_hook(self.module, self.function, self.name, self.metadata_group, self.hash)
        self.module, self.function, self.n_regs, self.n_spills, self.n_max_threads = driver.active.utils.load_binary(self.name, self.kernel, self.metadata.shared, device)
        warp_size = driver.active.get_current_target().warp_size
        if self.metadata.num_warps * warp_size > self.n_max_threads:
            raise_(OutOfResources(self.metadata.num_warps * warp_size, self.n_max_threads, "threads"))
        if knobs.runtime.kernel_load_end_hook is not None:
            knobs.runtime.kernel_load_end_hook(self.module, self.function, self.name, self.metadata_group, self.hash)
    @property
    def run(self):
        if self._run is None:
            self._init_handles()
        return self._run

class Launcher:
    def __init__(self, src, metadata):
        if src.failure:
            raise src.failure
        self.src = src
"""
KINDS = (
    "success",
    "shared",
    "tensor",
    "threads",
    "native",
    "start-hook",
    "end-hook",
    "launcher",
)


class ResourceError(RuntimeError):
    pass


def monitored(ledger, body):
    monitor = sys.monitoring
    slots = [number for number in range(6) if monitor.get_tool(number) is None]
    if not slots:
        raise ValueError("No free monitoring slot for isolated fixture")
    tool = slots[-1]
    errors = []

    def capture(frame, kind, value):
        if ledger.selected(frame):
            try:
                ledger.observe(frame, kind, value)
            except Exception as error:  # noqa: BLE001 - retain observation failure without changing caller
                errors.append((type(error).__name__, str(error)))

    def on_start(code, offset):
        capture(sys._getframe(1), "call", None)

    def on_return(code, offset, value):
        capture(sys._getframe(1), "return", value)

    def on_unwind(code, offset, error):
        capture(sys._getframe(1), "unwind", error)

    callbacks = {
        monitor.events.PY_START: on_start,
        monitor.events.PY_RETURN: on_return,
        monitor.events.PY_UNWIND: on_unwind,
    }
    monitor.use_tool_id(tool, "T051-isolated-fixture")
    try:
        assert monitor.get_events(tool) == 0
        for event, callback in callbacks.items():
            previous = monitor.register_callback(tool, event, callback)
            if previous is not None:
                monitor.register_callback(tool, event, previous)
                raise ValueError("Unowned fixture monitoring slot had a callback")
        monitor.set_events(tool, sum(callbacks))
        body()
    finally:
        monitor.set_events(tool, 0)
        for event, callback in callbacks.items():
            previous = monitor.register_callback(tool, event, None)
            if previous is not None and previous is not callback:
                monitor.register_callback(tool, event, previous)
        monitor.free_tool_id(tool)
    assert not errors, errors


def protocol(kernel, ledger=None):
    exceptions = []
    identity = []
    failed_property_identity = []

    def body():
        try:
            value = kernel.run
            identity.append(kernel.run is value)
        except BaseException as error:  # noqa: BLE001 - retain exact source exceptions
            exceptions.append(error)
        if type(kernel._run) is functools.partial:
            for _ in range(2):
                try:
                    kernel.run()
                except BaseException as error:  # noqa: BLE001 - retain exact source exceptions
                    exceptions.append(error)
        if exceptions and kernel._run is not None:
            failed_property_identity.append(kernel.run is kernel._run)
        # Explicit reentry retries failures before load and returns early after load.
        try:
            kernel._init_handles()
        except BaseException as error:  # noqa: BLE001 - retain exact source exception
            exceptions.append(error)

    if ledger:
        monitored(ledger, body)
    else:
        body()
    rows = [{"type": type(error).__name__, "args": error.args} for error in exceptions]
    if ledger and exceptions:
        observed = [
            value for _, value in ledger.live_events if isinstance(value, BaseException)
        ]
        assert all(any(value is error for value in observed) for error in exceptions)
    return {
        "exceptions": rows,
        "repeated_value_identity": identity,
        "failed_property_identity": failed_property_identity,
        "has_handles": kernel.module is not None and kernel.function is not None,
        "run_type": type(kernel._run).__name__,
    }, exceptions


def fixture(root, kind):
    path = root / "compiler.py"
    path.write_text(SOURCE)
    module = types.ModuleType("t051_fixture")
    error = RuntimeError("original fixture failure", kind)

    def fail(*args):
        raise error

    active = types.SimpleNamespace(
        get_current_device=lambda: 0,
        get_current_target=lambda: types.SimpleNamespace(warp_size=32),
    )
    active.utils = types.SimpleNamespace(
        load_binary=fail
        if kind == "native"
        else lambda *args: (
            "module",
            "function",
            2,
            0,
            64 if kind == "threads" else 1024,
        )
    )
    hooks = types.SimpleNamespace(
        kernel_load_start_hook=fail if kind == "start-hook" else None,
        kernel_load_end_hook=fail if kind == "end-hook" else None,
    )
    vars(module).update(
        copy=copy,
        functools=functools,
        OutOfResources=ResourceError,
        driver=types.SimpleNamespace(active=active),
        knobs=types.SimpleNamespace(runtime=hooks),
        max_shared_mem=lambda device: 65536,
    )
    exec(compile(SOURCE, str(path), "exec"), vars(module))  # noqa: S102
    active.launcher_cls = module.Launcher
    kernel = object.__new__(module.CompiledKernel)
    vars(kernel).update(
        module=None,
        function=None,
        _run=None,
        src=types.SimpleNamespace(failure=error if kind == "launcher" else None),
        metadata=types.SimpleNamespace(
            shared=65537 if kind == "shared" else 0,
            tmem_size=513 if kind == "tensor" else None,
            num_warps=4,
        ),
        kernel=b"fake",
        name="kernel",
        hash="fixture",
        metadata_group={},
    )
    native = root / "created-native.so"
    native.write_bytes(b"artificial native image")
    evidence = {
        "native_files": [construction.file_identity(native)],
        "mapping_paths": [str(native.resolve())],
        "compiler_calls": [["artificial compiler"]],
        "loader_calls": [str(native)],
    }
    ledger = lifecycle.LazyLedger(
        module,
        module.Launcher,
        {str(path.resolve()): construction.file_identity(path)},
        lambda: copy.deepcopy(evidence),
    )
    return module, kernel, ledger, evidence


def malformed(original):
    candidates = [
        (
            "partial-function",
            lambda r: r["attempts"][0]["partial"].__setitem__("function_id", -1),
        ),
        (
            "partial-code",
            lambda r: r["attempts"][0]["partial"].__setitem__("code_id", -1),
        ),
        (
            "resource-owner",
            lambda r: r["attempts"][0]["resource"].__setitem__("end_event", 0),
        ),
        ("missing-mapping", lambda r: r["evidence"]["mapping_paths"].clear()),
        ("source-code", lambda r: r["events"][0].__setitem__("code_id", -1)),
        ("report-rejected", lambda r: r.__setitem__("accepted", False)),
        (
            "missing-exception",
            lambda r: r["events"][r["attempts"][0]["end_event"]].pop("exception"),
        ),
        (
            "fabricated-success",
            lambda r: r["attempts"][0].__setitem__("can_satisfy_success", True),
        ),
        (
            "saved-owner",
            lambda r: r["attempts"][0]["partial"].__setitem__("saved_error_id", -1),
        ),
        (
            "partial-object",
            lambda r: r["attempts"][0]["partial"].__setitem__("object_id", -1),
        ),
        (
            "saved-original-alias",
            lambda r: r["attempts"][0]["resource"]["saved"].__setitem__(
                "object_id", r["attempts"][0]["resource"]["original"]["object_id"]
            ),
        ),
        ("missing-file", lambda r: r["evidence"]["native_files"].clear()),
        (
            "repeat-error",
            lambda r: r["repeats"][0]["raised"].__setitem__("object_id", -1),
        ),
        (
            "event-owner",
            lambda r: r["events"][r["attempts"][0]["end_event"]].__setitem__(
                "frame_id", -1
            ),
        ),
        ("event-order", lambda r: r["events"][0].__setitem__("index", 99)),
        ("missing-repeat-census", lambda r: r["repeats"].clear()),
        (
            "duplicate-repeat",
            lambda r: r["repeats"].append(copy.deepcopy(r["repeats"][0])),
        ),
        ("negative-repeat-owner", lambda r: r["repeats"][0].__setitem__("attempt", -1)),
        (
            "boolean-repeat-owner",
            lambda r: r["repeats"][0].__setitem__("attempt", False),
        ),
        (
            "negative-repeat-call",
            lambda r: r["repeats"][0].__setitem__("call_event", -1),
        ),
        (
            "wrong-repeat-end",
            lambda r: r["repeats"][0].__setitem__(
                "end_event", r["repeats"][1]["end_event"]
            ),
        ),
        (
            "negative-prior",
            lambda r: r["attempts"][-1].__setitem__("prior_attempt", -1),
        ),
        (
            "boolean-prior",
            lambda r: r["attempts"][-1].__setitem__("prior_attempt", False),
        ),
        (
            "missing-prior",
            lambda r: r["attempts"][-1].__setitem__("prior_attempt", None),
        ),
        (
            "self-prior",
            lambda r: r["attempts"][-1].__setitem__(
                "prior_attempt", len(r["attempts"]) - 1
            ),
        ),
    ]
    result = []
    for name, change in candidates:
        record = copy.deepcopy(original)
        change(record)
        try:
            lifecycle.validate_records(record)
        except (ValueError, KeyError, IndexError) as error:
            result.append({"name": name, "error": str(error), "record": record})
        else:
            raise AssertionError("Accepted malformed lazy record: " + name)
    return result


@unittest.skipUnless(
    sys.version_info[:2] == (3, 13), "reviewed CPython3.13 monitoring fixture"
)
class LazyLifecycleTests(unittest.TestCase):
    def test_all_source_branches_and_original_exceptions(self):
        for kind in KINDS:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                pairs = []
                for observed in (False, True):
                    output = root / str(observed)
                    output.mkdir()
                    _, kernel, ledger, _ = fixture(output, kind)
                    result, _ = protocol(kernel, ledger if observed else None)
                    pairs.append(result)
                    if observed:
                        report = ledger.verify()
                        self.assertEqual(
                            report["attempts"][0]["classification"],
                            "completed"
                            if kind == "success"
                            else "failed_resource"
                            if kind in ("shared", "tensor", "threads")
                            else "failed_other",
                        )
                        if kind in ("threads", "end-hook"):
                            self.assertEqual(
                                report["attempts"][1]["classification"], "reused_failed"
                            )
                        if kind in ("shared", "tensor", "threads"):
                            self.assertEqual(len(report["repeats"]), 2)
                self.assertEqual(pairs[0], pairs[1])

    def test_live_and_serialized_refusals(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            module, kernel, ledger, evidence = fixture(root, "shared")
            protocol(kernel, ledger)
            report = ledger.verify()
            self.assertEqual(len(malformed(report)), 25)
            original = kernel._run
            mutations = [
                (
                    "partial-function",
                    lambda: setattr(
                        kernel,
                        "_run",
                        functools.partial(lambda *args: None, original.args[0]),
                    ),
                ),
                (
                    "partial-error",
                    lambda: setattr(
                        kernel,
                        "_run",
                        functools.partial(original.func, ResourceError("other")),
                    ),
                ),
                ("fabricated-run", lambda: setattr(kernel, "_run", None)),
            ]
            for name, change in mutations:
                with self.subTest(name=name):
                    change()
                    with self.assertRaises(ValueError):
                        ledger.verify()
                    kernel._run = original
            saved = original.args[0]
            old_args = saved.args
            saved.args = ("changed",)
            with self.assertRaises(ValueError):
                ledger.verify()
            saved.args = old_args
            original_source = module._raise_error
            module._raise_error = lambda *args: None
            with self.assertRaises(ValueError):
                ledger.verify()
            module._raise_error = original_source
            files = evidence["native_files"]
            evidence["native_files"] = []
            with self.assertRaises(ValueError):
                ledger.verify()
            evidence["native_files"] = files
            ledger.verify()

    def test_reentry_cannot_promote_failed_or_use_stale_prior(self):
        for kind in ("success", "threads", "end-hook"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                _, kernel, ledger, _ = fixture(Path(directory), kind)
                protocol(kernel, ledger)
                monitored(ledger, kernel._init_handles)
                report = ledger.verify()
                self.assertEqual(report["attempts"][-1]["prior_attempt"], 1)
                for prior in (-1, 0, None, False, 2):
                    changed = copy.deepcopy(report)
                    changed["attempts"][-1]["prior_attempt"] = prior
                    with self.subTest(prior=prior), self.assertRaises(ValueError):
                        lifecycle.validate_records(changed)
                changed = copy.deepcopy(report)
                changed["attempts"][-1].update(
                    prior_attempt=-1,
                    classification="reused_completed",
                    can_satisfy_success=True,
                )
                with self.assertRaises(ValueError):
                    lifecycle.validate_records(changed)


if __name__ == "__main__":
    unittest.main()

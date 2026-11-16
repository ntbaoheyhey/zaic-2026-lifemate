"""T053 source-bound transport and native/lazy consumer composition."""

from __future__ import annotations

import copy
import types
from typing import ClassVar

import v13_cuda_construction as construction
import v13_cuda_receipts as receipts
import v13_launcher_construction as launcher
import v13_lazy_lifecycle as lazy
import v13_native_lifecycle as native
import v13_provenance_probe as provenance
import v13_thread_observer as transport

RESOURCE = "CompiledKernel._init_handles.<locals>.raise_"
LAZY = ("CompiledKernel._init_handles", RESOURCE, "_raise_error")
NATIVE = ("_load_module_from_path", "wrap_handle_tensordesc")
LINK_FIELDS = (
    "index",
    "event",
    "member",
    "function",
    "frame_id",
    "code_id",
    "globals_id",
    "thread_token",
    "thread_id",
    "native_thread_id",
)


def link(event):
    return {key: event[key] for key in LINK_FIELDS}


def consumers(event):
    if event["member"] == launcher.COMPILER_MEMBER and event["function"] in LAZY:
        return ["lazy"]
    if event["function"] in NATIVE and event["event"] == "return":
        return ["native"]
    return []


def launcher_source(witness, call):
    """Original generation contract with the tensor type bound to its retained image."""
    local = witness.live[call["index"]]["locals"]
    if local.get("name") == "cuda_utils":
        return receipts.utility_source(witness, call)
    if local.get("name") != launcher.NAME:
        raise ValueError("Unknown generated host extension")
    parent, events = launcher.constructor_events(witness, call)
    generated = receipts.only_return(events, "make_launcher")
    generation_call = witness.events[generated["call_index"]]
    launcher.verify_callable(witness, generation_call)
    if generation_call.get("parent_call") != parent["index"]:
        raise ValueError("Launcher generation belongs to another constructor")
    source = local.get("src")
    if source is not witness.live[generated["index"]]["result"]:
        raise ValueError("Compiled launcher source differs from generation")
    captured, generation = parent["launcher"], generation_call["launcher"]
    original = witness.live[parent["index"]]["locals"]
    obj = original["src"]
    current = {
        "object": construction.describe_value(obj),
        "signature": launcher.typed_value(launcher.field(obj, "signature")),
        "constants": launcher.typed_value(
            launcher.field(obj, "constants", {}), allow_opaque=True
        ),
        "argument_names": launcher.typed_value(
            launcher.field(launcher.field(obj, "fn"), "arg_names")
        ),
        "tensordesc_meta": launcher.typed_value(
            launcher.field(original["metadata"], "tensordesc_meta")
        ),
    }
    if (
        current != captured["source"]
        or generation["signature"] != captured["source"]["signature"]
        or generation["constants"] != captured["converted_constants"]
        or generation["tensordesc_meta"] != captured["source"]["tensordesc_meta"]
    ):
        raise ValueError("Launcher generation arguments differ from source metadata")
    tensor = witness.live[parent["index"]]["tensor_map"]
    if (
        tensor is None
        or witness.native is None
        or not any(
            row["exports"].get("PyCUtensorMap") is tensor
            for row in witness.native.live_loads
        )
    ):
        raise ValueError("Launcher tensor type has no captured native load")
    return launcher.NAME, launcher.source_digest(source)


def validate_links(events, dispositions, native_report, lazy_report):
    """Every transport event has one declared disposition and exact consumer links."""
    transport.validate_order(events)
    if len(events) != len(dispositions):
        raise ValueError("Transport-consumer disposition census differs")
    reports = {"native": native_report, "lazy": lazy_report}
    used = {"native": [], "lazy": []}
    for event, row in zip(events, dispositions, strict=True):
        if row.get("transport") != link(event) or row.get("errors") != []:
            raise ValueError("Consumer disposition differs or retained observer errors")
        expected = consumers(event)
        if [item.get("consumer") for item in row["consumers"]] != expected:
            raise ValueError("Missing, foreign or duplicate consumer disposition")
        for item in row["consumers"]:
            name, index = item["consumer"], item["index"]
            report = reports[name]
            if (
                report is None
                or type(index) is not int
                or index < 0
                or index >= len(report["events"])
            ):
                raise ValueError("Consumer link is not an existing nonnegative index")
            observed = report["events"][index]
            if observed.get("transport") != link(event):
                raise ValueError("Consumer source/thread/frame transport link differs")
            for field in ("code_id", "globals_id"):
                if observed[field] != event[field]:
                    raise ValueError("Consumer defining source differs")
            if name == "lazy":
                if (
                    any(
                        observed[field] != event[field]
                        for field in ("frame_id", "function")
                    )
                    or observed["kind"] != event["event"]
                ):
                    raise ValueError("Lazy consumer call identity differs")
                if (
                    event["event"] == "unwind"
                    and observed["exception"]["object_id"]
                    != event["exception"]["identity"]["object_id"]
                ):
                    raise ValueError("Lazy consumer original exception differs")
            elif observed["source"] != event["function"]:
                raise ValueError("Native consumer source differs")
            used[name].append(index)
    for name, report in reports.items():
        if report is not None and used[name] != list(range(len(report["events"]))):
            raise ValueError("Consumer events are missing, duplicated or reordered")


class CombinedWitness(transport.ThreadWitness):
    """Keep selected source code unchanged while joining the three observers."""

    calls: ClassVar[dict] = {
        **transport.ThreadWitness.calls,
        launcher.COMPILER_MEMBER: LAZY,
    }
    local_names = (*transport.ThreadWitness.local_names, "err", "cloned_err")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.native = None
        self.lazy = None
        self.dispositions = []
        self.current_frame = None

    def native_ledger(self):
        if self.native is None:
            build = self.modules[receipts.BUILD]
            backend = self.modules[launcher.BACKEND]
            functions = {
                "_load_module_from_path": build._load_module_from_path,
                "wrap_handle_tensordesc": backend.wrap_handle_tensordesc,
            }
            pins = {
                str(self.site / member): self.source_pins[member]
                for member in ("triton/runtime/build.py", launcher.DRIVER_MEMBER)
            }
            names = ("make_tensordesc_arg", "_BASE_ARGS_FORMAT_LEN")
            bindings = {"wrap_handle_tensordesc": {k: vars(backend)[k] for k in names}}
            self.native = native.NativeLedger(
                self.modules, functions, pins, globals_bindings=bindings
            )
        return self.native

    def lazy_evidence(self):
        loads = [] if self.native is None else self.native.loads
        files = {row["file"]["resolved_path"]: row["file"] for row in loads}
        return {
            "native_files": copy.deepcopy(list(files.values())),
            "mapping_paths": list(files),
            "compiler_calls": [
                row["index"]
                for row in self.events
                if row["event"] == "call" and row["function"] == "_build"
            ],
            "loader_calls": [
                row["index"]
                for row in self.events
                if row["event"] == "call"
                and row["function"] == "_load_module_from_path"
            ],
            "mapping_scope": "captured-load paths only; Linux mappings verified separately",
        }

    def lazy_ledger(self):
        if self.lazy is None:
            pins = {
                str(self.site / member): pin for member, pin in self.source_pins.items()
            }
            self.lazy = lazy.LazyLedger(
                self.modules[launcher.COMPILER],
                self.modules[launcher.BACKEND].CudaLauncher,
                pins,
                self.lazy_evidence,
            )
        return self.lazy

    def bind_frame(self, frame, member):
        if member != launcher.COMPILER_MEMBER or frame.f_code.co_qualname != RESOURCE:
            return super().bind_frame(frame, member)
        ledger = self.lazy_ledger()
        parent = frame.f_back
        function = parent.f_locals.get("raise_") if parent is not None else None
        if (
            frame.f_globals is not vars(self.modules[launcher.COMPILER])
            or frame.f_code is not ledger.raise_code
            or parent.f_code is not ledger.init.__code__
            or type(function) is not types.FunctionType
            or function.__code__ is not frame.f_code
            or function.__globals__ is not frame.f_globals
        ):
            raise ValueError("Nested resource raise lacks its exact source parent")
        return function

    def dispatch(self, frame, code, offset, kind, value):
        if not self.selected(frame):
            return
        with self.lock:
            if self.current_frame is not None:
                self.errors.append(
                    {"message": "Nested monitoring callback is unsupported"}
                )
                return
            self.current_frame = frame
            try:
                super().dispatch(frame, code, offset, kind, value)
            finally:
                self.current_frame = None

    def write_event(self, record):
        # Persist transport first; consumer errors cannot rewrite original source events.
        super().write_event(record)
        disposition = {"transport": link(record), "consumers": [], "errors": []}
        self.dispositions.append(disposition)
        try:
            if record["accepted"] is not True:
                raise ValueError("Refused transport event cannot satisfy a consumer")
            for name in consumers(record):
                ledger = (
                    self.native_ledger() if name == "native" else self.lazy_ledger()
                )
                index = len(ledger.events)
                if name == "native":
                    ledger.observe_return(self.current_frame, self.current["value"])
                else:
                    ledger.observe(
                        self.current_frame, self.current["kind"], self.current["value"]
                    )
                ledger.events[index]["transport"] = link(record)
                disposition["consumers"].append({"consumer": name, "index": index})
        except BaseException as error:  # noqa: BLE001 - never replace source exceptions
            row = provenance.error(error)
            disposition["errors"].append(row)
            self.errors.append(row)

    def joined(self, mappings):
        native_report = (
            self.native.verify(mappings) if self.native is not None else None
        )
        lazy_report = self.lazy.verify() if self.lazy is not None else None
        validate_links(self.events, self.dispositions, native_report, lazy_report)
        return {
            "accepted": not self.errors,
            "native": native_report,
            "lazy": lazy_report,
            "dispositions": copy.deepcopy(self.dispositions),
        }

    def report(self):
        return super().report() | {"dispositions": copy.deepcopy(self.dispositions)}

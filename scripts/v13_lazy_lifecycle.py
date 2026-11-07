"""Source-bound failed and completed lazy kernel initialization evidence (T051)."""

from __future__ import annotations

import copy
import functools
import types
from pathlib import Path

import v13_cuda_construction as construction
import v13_cuda_receipts as receipts
import v13_launcher_construction as launcher


def error_record(error):
    if not isinstance(error, BaseException):
        raise TypeError("Lazy unwind lacks an actual exception")
    return {
        "object_id": id(error),
        "type": {
            "module": type(error).__module__,
            "qualname": type(error).__qualname__,
        },
        "args": launcher.typed_value(error.args),
    }


def same_error(left, right):
    return left["type"] == right["type"] and left["args"] == right["args"]


def state_record(kernel):
    fields = vars(kernel)
    return {
        "kernel_id": id(kernel),
        "run_id": id(fields.get("_run")),
        "run_type": type(fields.get("_run")).__name__,
        "module": launcher.typed_value(fields.get("module"), allow_opaque=True),
        "function": launcher.typed_value(fields.get("function"), allow_opaque=True),
        "handles_present": fields.get("module") is not None
        and fields.get("function") is not None,
        "has_module": fields.get("module") is not None,
        "resource_fields": {
            name: launcher.typed_value(fields.get(name))
            for name in ("n_regs", "n_spills", "n_max_threads")
        },
    }


class LazyLedger:
    """Consume actual selected frames; preserve all failed initialization states."""

    def __init__(self, compiler, launcher_type, source_pins, evidence):
        self.compiler = compiler
        self.kernel_type = compiler.CompiledKernel
        self.launcher_type = launcher_type
        self.source_pins = source_pins
        self.evidence = evidence
        self.init = self.kernel_type._init_handles
        self.raise_error = compiler._raise_error
        self.functions = [self.init, self.raise_error, launcher_type.__init__]
        self.bindings = [(f, f.__code__, f.__globals__) for f in self.functions]
        codes = [
            code
            for code in self.init.__code__.co_consts
            if type(code) is types.CodeType and code.co_name == "raise_"
        ]
        if len(codes) != 1:
            raise ValueError("Lazy resource failure source is unavailable")
        self.raise_code = codes[0]
        self.globals = {
            name: self.init.__globals__[name]
            for name in (
                "copy",
                "functools",
                "_raise_error",
                "driver",
                "knobs",
                "OutOfResources",
                "max_shared_mem",
            )
        }
        self.deepcopy = copy.deepcopy
        self.partial_type = functools.partial
        self.events = []
        self.live_events = []
        self.attempts = []
        self.live_attempts = []
        self.active = {}
        self.latest = {}
        self.repeats = []
        self.active_repeats = {}
        self.verify_sources()

    def verify_sources(self):
        for path, expected in self.source_pins.items():
            actual = construction.file_identity(path)
            if any(actual[k] != expected[k] for k in ("sha256", "bytes")):
                raise ValueError("Lazy lifecycle selected source changed")
        for function, code, namespace in self.bindings:
            if (
                function.__code__ is not code
                or function.__globals__ is not namespace
                or str(Path(code.co_filename).resolve()) not in self.source_pins
            ):
                raise ValueError("Lazy lifecycle source function changed")
        if (
            self.compiler.CompiledKernel is not self.kernel_type
            or self.kernel_type._init_handles is not self.init
            or self.compiler._raise_error is not self.raise_error
            or self.launcher_type.__init__ is not self.functions[2]
            or copy.deepcopy is not self.deepcopy
            or functools.partial is not self.partial_type
            or any(
                self.init.__globals__.get(k) is not v for k, v in self.globals.items()
            )
        ):
            raise ValueError("Lazy lifecycle source binding changed")

    def selected(self, frame):
        return frame.f_code in (
            self.init.__code__,
            self.raise_code,
            self.raise_error.__code__,
        )

    def observe(self, frame, kind, value):
        self.verify_sources()
        if (
            kind not in ("call", "return", "unwind")
            or not self.selected(frame)
            or frame.f_globals is not self.init.__globals__
        ):
            raise ValueError("Lazy event is not an exact selected source frame")
        local = frame.f_locals
        event = {
            "index": len(self.events),
            "kind": kind,
            "frame_id": id(frame),
            "code_id": id(frame.f_code),
            "globals_id": id(frame.f_globals),
            "function": frame.f_code.co_qualname,
        }
        if kind == "unwind":
            event["exception"] = error_record(value)
        self.events.append(event)
        self.live_events.append((frame, value))
        if frame.f_code is self.raise_error.__code__:
            self.observe_repeat(frame, kind, value, event)
            return
        kernel = local.get("self")
        if type(kernel) is not self.kernel_type:
            raise ValueError("Lazy event has another kernel owner")
        event["state"] = state_record(kernel)
        if frame.f_code is self.init.__code__:
            if kind == "call":
                if id(kernel) in self.active:
                    raise ValueError("Overlapping initialization on the same kernel")
                prior = self.latest.get(id(kernel))
                row = {
                    "index": len(self.attempts),
                    "kernel_id": id(kernel),
                    "call_event": event["index"],
                    "before": state_record(kernel),
                    "prior_attempt": prior,
                }
                self.attempts.append(row)
                self.live_attempts.append({"kernel": kernel})
                self.active[id(kernel)] = row["index"]
            else:
                number = self.active.pop(id(kernel))
                row = self.attempts[number]
                live = self.live_attempts[number]
                row.update(
                    end_event=event["index"],
                    end_kind=kind,
                    after=state_record(kernel),
                    evidence=copy.deepcopy(self.evidence()),
                )
                run = vars(kernel).get("_run")
                live["run"] = run
                live["error"] = value if kind == "unwind" else None
                if kind == "unwind":
                    row["exception"] = error_record(value)
                    if "resource" in row:
                        self.check_resource(row, live, run, value)
                        row["classification"] = "failed_resource"
                    else:
                        if type(run) is functools.partial:
                            raise ValueError("Unrecognized failed lazy partial")
                        row["classification"] = "failed_other"
                elif row["before"]["has_module"]:
                    prior = row["prior_attempt"]
                    if prior is None:
                        raise ValueError(
                            "Unobserved initialized kernel cannot claim completion"
                        )
                    row["classification"] = (
                        "reused_completed"
                        if self.attempts[prior]["classification"]
                        in ("completed", "reused_completed")
                        else "reused_failed"
                    )
                else:
                    if (
                        type(run) is not self.launcher_type
                        or not row["after"]["handles_present"]
                    ):
                        raise ValueError(
                            "Completed kernel lacks native handles or source launcher"
                        )
                    row["classification"] = "completed"
                row["can_satisfy_success"] = row["classification"] in (
                    "completed",
                    "reused_completed",
                )
                if type(run) is self.launcher_type:
                    live["launcher"] = run
                    row["launcher_id"] = id(run)
                self.latest[id(kernel)] = number
        else:
            number = self.active.get(id(kernel))
            if number is None:
                raise ValueError("Resource raise has no active initialization")
            row, live = self.attempts[number], self.live_attempts[number]
            if kind == "call":
                if type(kernel._run) is not self.launcher_type:
                    raise ValueError("Resource failure lacks its created launcher")
                row["launcher_id"] = id(kernel._run)
                live["launcher"] = kernel._run
                row["resource"] = {
                    "call_event": event["index"],
                    "original": error_record(local["err"]),
                }
                live["original_error"] = local["err"]
            elif kind == "unwind":
                if value is not live["original_error"] or value is not local["err"]:
                    raise ValueError("Resource source replaced the original exception")
                saved = local["cloned_err"]
                row["resource"].update(
                    end_event=event["index"], saved=error_record(saved)
                )
                event["original"] = error_record(local["err"])
                event["saved"] = error_record(saved)
                live["saved_error"] = saved
            else:
                raise ValueError("Source resource raise unexpectedly returned")

    def check_resource(self, row, live, run, error):
        saved = live.get("saved_error")
        if (
            error is not live["original_error"]
            or saved is error
            or type(run) is not functools.partial
            or run.func is not self.raise_error
            or len(run.args) != 1
            or run.args[0] is not saved
            or run.keywords
            or not same_error(error_record(saved), error_record(error))
        ):
            raise ValueError("Source-defined failure partial or error owner differs")
        row["partial"] = {
            "object_id": id(run),
            "function_id": id(run.func),
            "code_id": id(run.func.__code__),
            "saved_error_id": id(saved),
        }

    def observe_repeat(self, frame, kind, value, event):
        saved = frame.f_locals["err"]
        matches = [
            i
            for i, live in enumerate(self.live_attempts)
            if live.get("saved_error") is saved
        ]
        if len(matches) != 1:
            raise ValueError("Retained error has no observed resource owner")
        number = matches[0]
        event["attempt"] = number
        event["saved"] = error_record(saved)
        if kind == "call":
            self.active_repeats[id(frame)] = event["index"]
        elif kind == "unwind":
            if value is saved or not same_error(
                error_record(value), error_record(saved)
            ):
                raise ValueError(
                    "Retained error source did not raise an equivalent copy"
                )
            self.repeats.append(
                {
                    "attempt": number,
                    "call_event": self.active_repeats.pop(id(frame)),
                    "end_event": event["index"],
                    "saved": error_record(saved),
                    "raised": error_record(value),
                }
            )
        else:
            raise ValueError("Retained error source unexpectedly returned")

    def verify(self):
        self.verify_sources()
        if self.active or self.active_repeats:
            raise ValueError("Lazy lifecycle contains unfinished calls")
        current_evidence = self.evidence()
        verify_evidence(current_evidence)
        for row, live in zip(self.attempts, self.live_attempts, strict=True):
            verify_evidence(row["evidence"])
            if "classification" not in row:
                raise ValueError("Unfinished lazy initialization")
            for file in row["evidence"]["native_files"]:
                if not any(
                    receipts.same_file(file, item)
                    for item in current_evidence["native_files"]
                ):
                    raise ValueError("Partial-created native receipt is missing")
                if not receipts.same_file(
                    file, construction.file_identity(file["path"])
                ):
                    raise ValueError("Partial-created native file changed")
            if (
                row["evidence"]["compiler_calls"]
                != current_evidence["compiler_calls"][
                    : len(row["evidence"]["compiler_calls"])
                ]
                or row["evidence"]["loader_calls"]
                != current_evidence["loader_calls"][
                    : len(row["evidence"]["loader_calls"])
                ]
            ):
                raise ValueError("Partial-created compiler or loader receipts changed")
            if "saved_error" in live:
                if error_record(live["saved_error"]) != row["resource"]["saved"]:
                    raise ValueError("Saved resource error changed")
                self.check_resource(
                    copy.deepcopy(row), live, live["run"], live["error"]
                )
            if (
                "error" in live
                and live["error"] is not None
                and error_record(live["error"]) != row["exception"]
            ):
                raise ValueError("Original initialization error changed")
            if self.latest[id(live["kernel"])] == row["index"] and (
                state_record(live["kernel"]) != row["after"]
                or live["kernel"]._run is not live["run"]
            ):
                raise ValueError(
                    "Current lazy kernel differs from its latest observed state"
                )
        report = {
            "accepted": True,
            "sources": {
                "init": {
                    "code_id": id(self.init.__code__),
                    "function": self.init.__qualname__,
                },
                "resource": {
                    "code_id": id(self.raise_code),
                    "function": self.raise_code.co_qualname,
                },
                "repeat": {
                    "code_id": id(self.raise_error.__code__),
                    "function": self.raise_error.__qualname__,
                    "function_id": id(self.raise_error),
                },
                "globals_id": id(self.init.__globals__),
            },
            "events": copy.deepcopy(self.events),
            "attempts": copy.deepcopy(self.attempts),
            "repeats": copy.deepcopy(self.repeats),
            "evidence": copy.deepcopy(current_evidence),
        }
        validate_records(report)
        return report


def validate_records(report):
    if report.get("accepted") is not True:
        raise ValueError("Lazy lifecycle observation was not accepted")
    sources = report["sources"]
    verify_evidence(report["evidence"])
    selected = {
        sources[key]["function"]: sources[key]["code_id"]
        for key in ("init", "resource", "repeat")
    }
    events = report["events"]
    stacks = {}
    threaded = any("transport" in event for event in events)
    init_calls = set()
    repeat_calls = set()
    endings = {}
    parents = {}
    for index, event in enumerate(events):
        token = None
        if threaded:
            transport = event.get("transport", {})
            token = transport.get("thread_token")
            if type(token) is not int or token < 0:
                raise ValueError("Lazy event lacks authenticated thread ownership")
        stack = stacks.setdefault(token, [])
        if event["index"] != index or event["kind"] not in ("call", "return", "unwind"):
            raise ValueError("Lazy event order or type differs")
        if event["kind"] == "unwind" and not event.get("exception"):
            raise ValueError("Lazy unwind exception is missing")
        if (
            event["function"] not in selected
            or event["code_id"] != selected[event["function"]]
            or event["globals_id"] != sources["globals_id"]
            or any(
                type(event[key]) is not int or event[key] <= 0
                for key in ("frame_id", "code_id", "globals_id")
            )
        ):
            raise ValueError("Lazy selected source or frame identity differs")
        if event["kind"] == "call":
            parents[index] = stack[-1]["index"] if stack else None
            stack.append(event)
            if event["function"] == sources["init"]["function"]:
                init_calls.add(index)
            if event["function"] == sources["repeat"]["function"]:
                repeat_calls.add(index)
        else:
            if not stack:
                raise ValueError("Lazy return has no active call")
            called = stack.pop()
            if any(
                event[key] != called[key]
                for key in ("frame_id", "code_id", "globals_id", "function")
            ):
                raise ValueError("Lazy return refers to another call")
            endings[called["index"]] = index
    if any(stacks.values()):
        raise ValueError("Lazy events contain unfinished calls")
    if init_calls != {row["call_event"] for row in report["attempts"]} or len(
        init_calls
    ) != len(report["attempts"]):
        raise ValueError("Lazy initialization census is incomplete")
    latest = {}
    previous_call = -1

    def event_pair(row):
        for key in ("call_event", "end_event"):
            if type(row[key]) is not int or not 0 <= row[key] < len(events):
                raise ValueError("Lazy event reference is not a nonnegative index")
        if endings.get(row["call_event"]) != row["end_event"]:
            raise ValueError("Lazy event pair differs from the observed stack")
        return events[row["call_event"]], events[row["end_event"]]

    for number, row in enumerate(report["attempts"]):
        verify_evidence(row["evidence"])
        start, end = event_pair(row)
        prior = row["prior_attempt"]
        expected_prior = latest.get(row["kernel_id"])
        if (
            row["call_event"] <= previous_call
            or (
                prior is not None
                and (type(prior) is not int or not 0 <= prior < number)
            )
            or prior != expected_prior
            or (
                prior is not None
                and report["attempts"][prior]["end_event"] >= row["call_event"]
            )
        ):
            raise ValueError(
                "Lazy prior must be the latest earlier same-kernel attempt"
            )
        latest[row["kernel_id"]] = number
        previous_call = row["call_event"]
        if (
            row["index"] != number
            or start["kind"] != "call"
            or end["kind"] != row["end_kind"]
            or start["frame_id"] != end["frame_id"]
            or row["call_event"] >= row["end_event"]
        ):
            raise ValueError("Lazy attempt event binding differs")
        if start["state"] != row["before"] or end["state"] != row["after"]:
            raise ValueError("Lazy state evidence differs")
        if (
            row["kernel_id"] != row["before"]["kernel_id"]
            or row["kernel_id"] != row["after"]["kernel_id"]
            or start["function"] != sources["init"]["function"]
            or type(row["can_satisfy_success"]) is not bool
        ):
            raise ValueError("Lazy owner or completion type differs")
        status = row["classification"]
        if status not in (
            "completed",
            "reused_completed",
            "failed_resource",
            "failed_other",
            "reused_failed",
        ) or row["can_satisfy_success"] != (
            status in ("completed", "reused_completed")
        ):
            raise ValueError("Lazy classification differs")
        if status in ("completed", "reused_completed"):
            if (
                end["kind"] != "return"
                or not row["after"]["handles_present"]
                or row["after"]["run_id"] != row.get("launcher_id")
            ):
                raise ValueError("Fabricated successful lazy initialization")
        elif status in ("failed_resource", "failed_other") and (
            end["kind"] != "unwind" or row["exception"] != end["exception"]
        ):
            raise ValueError("Failed initialization lost its original exception")
        if status == "failed_resource":
            resource = row["resource"]
            partial = row["partial"]
            resource_start, nested = event_pair(resource)
            if (
                nested["function"] != sources["resource"]["function"]
                or resource_start["function"] != nested["function"]
                or resource_start["state"]["kernel_id"] != row["kernel_id"]
                or resource_start["state"]["run_id"] != row["launcher_id"]
                or parents[resource["call_event"]] != row["call_event"]
                or nested["exception"] != resource["original"]
                or nested["original"] != resource["original"]
                or nested["saved"] != resource["saved"]
                or not row["call_event"]
                < resource["call_event"]
                < resource["end_event"]
                < row["end_event"]
                or partial["function_id"] != sources["repeat"]["function_id"]
                or partial["code_id"] != sources["repeat"]["code_id"]
            ):
                raise ValueError(
                    "Source-defined partial or nested exception link differs"
                )
            if (
                row["exception"] != resource["original"]
                or resource["saved"]["object_id"] == resource["original"]["object_id"]
                or not same_error(resource["saved"], resource["original"])
                or partial["saved_error_id"] != resource["saved"]["object_id"]
                or partial["object_id"] != row["after"]["run_id"]
            ):
                raise ValueError("Resource partial owner or cloned exception differs")
        if status.startswith("reused_"):
            prior = row["prior_attempt"]
            if (
                type(prior) is not int
                or not 0 <= prior < number
                or not row["before"]["has_module"]
                or end["kind"] != "return"
            ):
                raise ValueError("Reused initialization has no earlier state")
            old = report["attempts"][prior]
            if (
                old["kernel_id"] != row["kernel_id"]
                or old["can_satisfy_success"] != row["can_satisfy_success"]
                or row["before"] != row["after"]
                or old["after"] != row["before"]
            ):
                raise ValueError("Reused failed initialization claimed success")
        for file in row["evidence"]["native_files"]:
            if file.get("status") != "ok" or file.get("stable_during_read") is not True:
                raise ValueError("Partial native file fingerprint is unstable")
            if not any(
                receipts.same_file(file, item)
                for item in report["evidence"]["native_files"]
            ):
                raise ValueError("Serialized partial-created file receipt is missing")
        for key in ("compiler_calls", "loader_calls"):
            if (
                row["evidence"][key]
                != report["evidence"][key][: len(row["evidence"][key])]
            ):
                raise ValueError("Serialized partial construction receipts differ")
    if repeat_calls != {row["call_event"] for row in report["repeats"]} or len(
        repeat_calls
    ) != len(report["repeats"]):
        raise ValueError("Retained error repeat census is incomplete or duplicated")
    for row in report["repeats"]:
        start, end = event_pair(row)
        if type(row["attempt"]) is not int or not 0 <= row["attempt"] < len(
            report["attempts"]
        ):
            raise ValueError("Repeated error has no earlier resource owner")
        attempt = report["attempts"][row["attempt"]]
        if (
            attempt["classification"] != "failed_resource"
            or attempt["end_event"] >= row["call_event"]
            or start["function"] != sources["repeat"]["function"]
            or row["saved"] != attempt["resource"]["saved"]
            or not same_error(row["saved"], row["raised"])
            or row["saved"]["object_id"] == row["raised"]["object_id"]
            or events[row["end_event"]]["exception"] != row["raised"]
            or events[row["call_event"]]["saved"] != row["saved"]
            or events[row["end_event"]]["saved"] != row["saved"]
            or events[row["call_event"]]["attempt"] != row["attempt"]
            or events[row["end_event"]]["attempt"] != row["attempt"]
            or events[row["call_event"]]["kind"] != "call"
            or events[row["end_event"]]["kind"] != "unwind"
        ):
            raise ValueError("Repeated retained error differs from source behavior")
    return {
        "accepted": True,
        "attempts": len(report["attempts"]),
        "repeats": len(report["repeats"]),
    }


def verify_evidence(evidence):
    paths = [file["resolved_path"] for file in evidence["native_files"]]
    if (
        len(paths) != len(set(paths))
        or sorted(paths) != sorted(evidence["mapping_paths"])
        or type(evidence["compiler_calls"]) is not list
        or type(evidence["loader_calls"]) is not list
    ):
        raise ValueError(
            "Partial-created native mapping or construction census differs"
        )

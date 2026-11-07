"""T050 CPU component for interpreter-wide construction observation."""

from __future__ import annotations

import sys
import threading

import v13_cuda_construction as construction
import v13_launcher_construction as launcher
import v13_provenance_probe as provenance


def validate_order(events):
    """Validate serialized thread ownership and the complete selected call stack."""
    stacks = {}
    identities = {}
    for index, event in enumerate(events):
        if (
            type(event.get("index")) is not int
            or event["index"] != index
            or event.get("accepted") is not True
        ):
            raise ValueError("Missing, reordered or refused construction event")
        token = event.get("thread_token")
        identity = (event.get("thread_id"), event.get("native_thread_id"))
        if (
            type(token) is not int
            or token < 0
            or any(type(value) is not int or value <= 0 for value in identity)
        ):
            raise ValueError("Construction thread identity is incomplete")
        if identities.setdefault(token, identity) != identity:
            raise ValueError("Construction thread identity changed")
        stack = stacks.setdefault(token, [])
        kind = event["event"]
        if kind == "call":
            parent = stack[-1] if stack else None
            actual_parent = event.get("parent_call")
            if actual_parent != parent or type(actual_parent) is not type(parent):
                raise ValueError("Construction parent crosses a thread or call")
            stack.append(index)
        elif kind in ("return", "unwind"):
            if (
                type(event.get("call_index")) is not int
                or not stack
                or stack.pop() != event["call_index"]
            ):
                raise ValueError("Construction return crosses a thread or call")
            called = events[event["call_index"]]
            for field in ("frame_id", "code_id", "globals_id", "function", "member"):
                if event.get(field) != called.get(field):
                    raise ValueError("Construction return identity differs")
            if kind == "unwind" and not event.get("exception"):
                raise ValueError("Unwinding construction lacks its exception")
        else:
            raise ValueError("Unsupported construction event")
    if any(stacks.values()):
        raise ValueError("Construction journal contains unfinished calls")


class ThreadWitness(launcher.LauncherWitness):
    """Use CPython monitoring while retaining the existing source-bound capture."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.lock = threading.RLock()
        self.thread_local = threading.local()
        self.thread_count = 0
        self.current = None
        self.tool_id = None
        self.tool_name = f"lifemate-T050-{id(self)}"
        self.callbacks = {}
        self.event_mask = 0

    def selected(self, frame):
        member = self.paths.get(frame.f_code.co_filename)
        return member is not None and frame.f_code.co_qualname in self.calls[member]

    def start(self):
        if sys.version_info[:2] != (3, 13) or not hasattr(sys, "monitoring"):
            raise ValueError("T050 requires the reviewed CPython 3.13 runtime")
        if self.installed or self.restored:
            raise ValueError("Construction observation has already started")
        self.verify_sources()
        monitoring = sys.monitoring
        available = [
            number for number in range(6) if monitoring.get_tool(number) is None
        ]
        if not available:
            raise ValueError("All monitoring tool slots are already owned")
        self.tool_id = available[-1]
        events = monitoring.events
        self.callbacks = {
            events.PY_START: self.on_start,
            events.PY_RETURN: self.on_return,
            events.PY_UNWIND: self.on_unwind,
        }
        self.event_mask = events.PY_START | events.PY_RETURN | events.PY_UNWIND
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        self.stream = self.journal.open("x", encoding="utf-8")
        claimed = False
        try:
            monitoring.use_tool_id(self.tool_id, self.tool_name)
            claimed = True
            if monitoring.get_events(self.tool_id):
                raise ValueError("Unowned monitoring slot retains active events")
            for event, callback in self.callbacks.items():
                previous = monitoring.register_callback(self.tool_id, event, callback)
                if previous is not None:
                    monitoring.register_callback(self.tool_id, event, previous)
                    raise ValueError("Unowned monitoring slot retains a callback")
            for frame in sys._current_frames().values():
                while frame is not None:
                    if self.selected(frame):
                        raise ValueError(
                            "Selected construction was active before observation"
                        )
                    frame = frame.f_back
            self.installed = True
            monitoring.set_events(self.tool_id, self.event_mask)
        except BaseException:
            if claimed:
                self.remove_owned_callbacks()
                monitoring.free_tool_id(self.tool_id)
            self.stream.close()
            self.installed = False
            raise

    def remove_owned_callbacks(self):
        for event, callback in self.callbacks.items():
            previous = sys.monitoring.register_callback(self.tool_id, event, None)
            if previous is not None and previous is not callback:
                sys.monitoring.register_callback(self.tool_id, event, previous)

    def check_callback(self):
        monitoring = sys.monitoring
        if (
            not self.installed
            or monitoring.get_tool(self.tool_id) != self.tool_name
            or monitoring.get_events(self.tool_id) != self.event_mask
        ):
            raise ValueError("Construction monitoring ownership or event mask differs")
        for event, callback in self.callbacks.items():
            previous = monitoring.register_callback(self.tool_id, event, callback)
            if previous is not callback:
                monitoring.register_callback(self.tool_id, event, previous)
                raise ValueError("Construction monitoring callback was substituted")

    def on_start(self, code, offset):
        self.dispatch(sys._getframe(1), code, offset, "call", None)

    def on_return(self, code, offset, value):
        self.dispatch(sys._getframe(1), code, offset, "return", value)

    def on_unwind(self, code, offset, error):
        self.dispatch(sys._getframe(1), code, offset, "unwind", error)

    def dispatch(self, frame, code, offset, kind, value):
        if not self.selected(frame):
            return
        with self.lock:
            try:
                if frame.f_code is not code:
                    raise ValueError("Monitoring callback frame differs from its code")
                token = getattr(self.thread_local, "token", None)
                if token is None:
                    token = self.thread_count
                    self.thread_count += 1
                    self.thread_local.token = token
                self.current = {
                    "kind": kind,
                    "value": value,
                    "frame_id": id(frame),
                    "instruction_offset": offset,
                    "thread_token": token,
                    "thread_id": threading.get_ident(),
                    "native_thread_id": threading.get_native_id(),
                }
                event = "return" if kind == "unwind" else kind
                result = None if kind == "unwind" else value
                super().observe(frame, event, result)
            except BaseException as error:  # noqa: BLE001 - preserve caller behavior
                self.errors.append(provenance.error(error))
            finally:
                self.current = None

    def write_event(self, record):
        context = self.current
        record.update(
            {
                key: context[key]
                for key in (
                    "frame_id",
                    "instruction_offset",
                    "thread_token",
                    "thread_id",
                    "native_thread_id",
                )
            }
        )
        if context["kind"] == "unwind":
            error = context["value"]
            record["event"] = "unwind"
            record["exception"] = {
                "identity": construction.describe_value(error),
                "arguments": construction.describe_value(error.args),
            }
            self.live[record["index"]]["exception"] = error
        super().write_event(record)

    def stop(self):
        with self.lock:
            self.check_callback()
            if self.active_frames:
                raise ValueError("Cannot stop during selected construction")
            sys.monitoring.set_events(self.tool_id, 0)
            self.remove_owned_callbacks()
            sys.monitoring.free_tool_id(self.tool_id)
            self.installed = False
            self.restored = True
            self.stream.close()
            self.verify_sources()
            validate_order(self.events)
            if self.errors:
                raise ValueError("Construction observation retained capture errors")

    def report(self):
        return super().report() | {
            "transport": "CPython3.13-interpreter-monitoring",
            "thread_count": self.thread_count,
            "tool_id": self.tool_id,
            "event_mask": self.event_mask,
        }

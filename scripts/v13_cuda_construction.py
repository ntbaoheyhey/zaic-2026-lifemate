"""Passive construction records for the reviewed Triton CUDA utility."""

from __future__ import annotations

import functools
import hashlib
import inspect
import json
import os
import sys
import types
from pathlib import Path

import v13_dynamic_modules as dynamic
import v13_provenance_probe as provenance

CALLS = {
    "triton/backends/nvidia/driver.py": (
        "CudaUtils.__new__",
        "CudaUtils.__init__",
    ),
    "triton/runtime/build.py": (
        "compile_module_from_src",
        "platform_key",
        "_build",
        "_load_module_from_path",
    ),
    "triton/runtime/cache.py": (
        "get_cache_manager",
        "FileCacheManager.__init__",
        "FileCacheManager.get_file",
        "FileCacheManager.put",
    ),
}
LOCAL_NAMES = (
    "self",
    "cls",
    "src",
    "name",
    "library_dirs",
    "include_dirs",
    "libraries",
    "ccflags",
    "key",
    "suffix",
    "cache",
    "cache_path",
    "filename",
    "data",
    "binary",
    "override",
    "dump",
    "srcdir",
    "src_path",
    "so",
    "impl",
    "cc",
    "cc_cmd",
    "scheme",
    "py_include_dir",
    "custom_backend_dirs",
    "path",
    "mod",
)
OBJECT_FIELDS = ("key", "cache_dir", "lock_path")
ENVIRONMENT_NAMES = (
    "CC",
    "TRITON_CACHE_DIR",
    "TRITON_HOME",
    "TRITON_CACHE_MANAGER",
    "TRITON_REMOTE_CACHE_BACKEND",
    "TRITON_CUDACRT_PATH",
    "TRITON_CUDART_PATH",
    "TRITON_LIBCUDA_PATH",
    "LD_LIBRARY_PATH",
)


def describe_value(value):
    """Serialize observed values without invoking arbitrary repr or properties."""
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is bytes:
        return {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    if type(value) in (list, tuple):
        return [describe_value(item) for item in value]
    return {"object_id": id(value), "type": dynamic.type_name(value)}


def source_function(namespace, qualified_name):
    """Resolve a finite source function through direct namespace dictionaries."""
    parts = qualified_name.split(".")
    value = namespace.get(parts[0])
    for name in parts[1:]:
        value = dynamic.dictionary(value).get(name)
    if type(value) is staticmethod:
        value = value.__func__
    if type(value) is functools._lru_cache_wrapper:
        value = dynamic.dictionary(value).get("__wrapped__")
    if type(value) is not types.FunctionType:
        raise ValueError("Selected construction function identity is unresolved")
    return value


def knob_state(knobs):
    """Capture direct knob state without resolving a configurable descriptor."""
    namespace = dynamic.dictionary(knobs)
    build = namespace.get("build")
    cache = namespace.get("cache")
    cache_fields = dynamic.dictionary(cache)
    return {
        "build": build,
        "cache": cache,
        "build_impl": inspect.getattr_static(build, "impl", None),
        "manager_descriptor": inspect.getattr_static(
            type(cache), "manager_class", None
        ),
        "manager_present": "manager_class" in cache_fields,
        "manager_value": cache_fields.get("manager_class"),
        "manager_environment": os.environ.get("TRITON_CACHE_MANAGER"),
    }


def file_identity(path):
    """Retain device and inode alongside the existing stable-byte fingerprint."""
    path = Path(path)
    before = path.stat()
    result = provenance.fingerprint(path)
    after = path.stat()
    result.update(device=after.st_dev, inode=after.st_ino)
    if result.get("status") != "ok" or (
        before.st_dev,
        before.st_ino,
        before.st_size,
        before.st_mtime_ns,
    ) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("Generated file changed during observation")
    return result


class ConstructionWitness:
    """Capture normal calls before imports and preserve every observation error."""

    calls = CALLS
    local_names = LOCAL_NAMES

    def __init__(self, site, source_pins, journal, *, modules=None):
        self.site = Path(site).resolve()
        self.source_pins = {member: dict(pin) for member, pin in source_pins.items()}
        self.journal = Path(journal)
        self.modules = sys.modules if modules is None else modules
        self.events = []
        self.live = {}
        self.errors = []
        self.active_frames = {}
        self.installed = False
        self.restored = False
        self.sources = {}
        self.paths = {str(self.site / name): name for name in self.calls}
        self.callback = self.observe
        self.previous_callback = None
        self.stream = None

    def verify_sources(self):
        self.sources = {}
        for member, expected in self.source_pins.items():
            actual = file_identity(self.site / member)
            self.sources[member] = actual
            if any(actual.get(key) != expected[key] for key in ("sha256", "bytes")):
                raise ValueError("Selected construction source bytes differ")
        if not set(self.calls) <= set(self.sources):
            raise ValueError("Construction source inventory is incomplete")
        return self.sources

    def start(self):
        if self.installed or self.restored:
            raise ValueError("Construction observation has already started")
        if sys.getprofile() is not None:
            raise ValueError("Existing profiling callback is unsupported")
        self.verify_sources()
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        self.stream = self.journal.open("x", encoding="utf-8")
        self.installed = True
        sys.setprofile(self.callback)

    def check_callback(self):
        if not self.installed or sys.getprofile() is not self.callback:
            raise ValueError("Active construction profiling callback differs")

    def stop(self):
        if not self.installed:
            raise ValueError("Construction observation is inactive")
        try:
            self.check_callback()
        except Exception as error:  # noqa: BLE001 - retain observer failure
            self.errors.append(provenance.error(error))
        finally:
            sys.setprofile(self.previous_callback)
            self.installed = False
            self.restored = True
            if self.stream is not None:
                self.stream.close()

    def bind_frame(self, frame, member):
        namespace = frame.f_globals
        module_name = member.removesuffix(".py").replace("/", ".")
        module = self.modules.get(module_name)
        if (
            type(module) is not types.ModuleType
            or dynamic.dictionary(module) is not namespace
            or namespace.get("__name__") != module_name
            or Path(namespace.get("__file__", "")).resolve() != self.site / member
        ):
            raise ValueError("Construction defining module or globals differ")
        function = source_function(namespace, frame.f_code.co_qualname)
        if (
            function.__code__ is not frame.f_code
            or function.__globals__ is not namespace
        ):
            raise ValueError("Construction callable or code object differs")
        return function

    def write_event(self, event):
        self.stream.write(json.dumps(event, allow_nan=False) + "\n")
        self.stream.flush()

    def observe(self, frame, event, result):
        if event not in ("call", "return"):
            return
        member = self.paths.get(frame.f_code.co_filename)
        if member is None or frame.f_code.co_qualname not in self.calls[member]:
            return
        record = {
            "index": len(self.events),
            "event": event,
            "member": member,
            "function": frame.f_code.co_qualname,
            "code_id": id(frame.f_code),
            "globals_id": id(frame.f_globals),
            "accepted": False,
        }
        self.events.append(record)
        try:
            if event == "call" and frame.f_code.co_name == "compile_module_from_src":
                self.verify_sources()
            function = self.bind_frame(frame, member)
            record["callable_id"] = id(function)
            local = {
                name: frame.f_locals[name]
                for name in self.local_names
                if name in frame.f_locals
            }
            self.live[record["index"]] = {
                "locals": local,
                "result": result,
                "function": function,
            }
            record["locals"] = {
                name: describe_value(value) for name, value in local.items()
            }
            record["object_fields"] = {
                name: {
                    key: describe_value(value)
                    for key, value in dynamic.dictionary(local[name]).items()
                    if key in OBJECT_FIELDS
                }
                for name in ("self", "cache")
                if name in local
            }
            if frame.f_code.co_name == "compile_module_from_src":
                names = (
                    "_build",
                    "_load_module_from_path",
                    "platform_key",
                    "get_cache_manager",
                )
                hooks = {name: frame.f_globals.get(name) for name in names}
                self.live[record["index"]]["hooks"] = hooks
                record["hooks"] = {
                    name: describe_value(value) for name, value in hooks.items()
                }
                knobs = frame.f_globals.get("knobs")
                state = knob_state(knobs)
                self.live[record["index"]]["knob_state"] = state
                record["knob_state"] = {
                    name: describe_value(value) for name, value in state.items()
                }
                implementation = state["build_impl"]
                self.live[record["index"]]["build_impl"] = implementation
                record["build_impl"] = describe_value(implementation)
                self.live[record["index"]]["knobs"] = knobs
                record["knobs"] = describe_value(knobs)
            if (
                type(local.get("src")) is str
                and frame.f_code.co_name == "compile_module_from_src"
            ):
                raw = local["src"].encode()
                record["locals"]["src"] = {
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            record["environment"] = {
                name: os.environ.get(name) for name in ENVIRONMENT_NAMES
            }
            if event == "call" and frame.f_code.co_name == "_build":
                record["input_file"] = file_identity(local["src"])
            if event == "call":
                parent = frame.f_back
                while parent is not None and id(parent) not in self.active_frames:
                    parent = parent.f_back
                record["parent_call"] = self.active_frames.get(id(parent))
                self.active_frames[id(frame)] = record["index"]
            else:
                record["call_index"] = self.active_frames.pop(id(frame))
                record["result"] = describe_value(result)
                record["return_none_ambiguous"] = result is None
                if type(result) is str and frame.f_code.co_qualname in (
                    "_build",
                    "FileCacheManager.put",
                    "FileCacheManager.get_file",
                ):
                    record["file"] = file_identity(result)
                if (
                    frame.f_code.co_name == "_load_module_from_path"
                    and type(result) is types.ModuleType
                ):
                    record["module"] = dynamic.describe(result)
                    record["file"] = file_identity(local["path"])
            record["accepted"] = True
        except Exception as error:  # noqa: BLE001 - preserve original call behavior
            record["error"] = provenance.error(error)
            self.errors.append(record["error"])
        try:
            self.write_event(record)
        except Exception as error:  # noqa: BLE001 - never replace observed exceptions
            self.errors.append(provenance.error(error))

    def report(self):
        """Publish raw evidence while successful-construction checks remain explicit."""
        return {
            "sources": self.sources,
            "events": self.events,
            "errors": self.errors,
            "active_calls": list(self.active_frames.values()),
            "installed": self.installed,
            "restored": self.restored,
        }

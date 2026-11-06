"""Validate observed CUDA utility construction and same-pair cache receipts."""

from __future__ import annotations

import base64
import hashlib
import types
from pathlib import Path

import v13_cuda_construction as construction
import v13_dynamic_modules as dynamic
import v13_provenance_probe as provenance

BUILD = "triton.runtime.build"
CACHE = "triton.runtime.cache"
FILE_FIELDS = ("path", "resolved_path", "sha256", "bytes", "device", "inode")
ARGUMENT_FIELDS = ("library_dirs", "include_dirs", "libraries", "ccflags")


def same_file(left, right):
    return left.get("status") == right.get("status") == "ok" and all(
        left.get(key) == right.get(key) for key in FILE_FIELDS
    )


def request_arguments(local):
    result = {}
    for name in ARGUMENT_FIELDS:
        value = local[name]
        if value is not None and (
            type(value) is not list or any(type(item) is not str for item in value)
        ):
            raise ValueError("Unsupported ordered construction arguments")
        result[name] = value
    return result


def children(events, root):
    """Keep every selected nested call and its original return record."""
    calls = {root["index"]}
    result = []
    for event in events[root["index"] + 1 :]:
        if event["event"] == "call" and event.get("parent_call") in calls:
            calls.add(event["index"])
            result.append(event)
        elif event["event"] == "return" and event.get("call_index") in calls:
            result.append(event)
    return result


def only_return(events, name):
    selected = [
        row for row in events if row["event"] == "return" and row["function"] == name
    ]
    if len(selected) != 1 or not selected[0]["accepted"]:
        raise ValueError("Incomplete or repeated construction return for " + name)
    return selected[0]


def validate_hooks(witness, call, evidence):
    live = witness.live[call["index"]]
    build = dynamic.dictionary(witness.modules.get(BUILD))
    cache = dynamic.dictionary(witness.modules.get(CACHE))
    backend = dynamic.dictionary(witness.modules.get("triton.backends.nvidia.driver"))
    knobs = witness.modules.get("triton.knobs")
    current_state = construction.knob_state(knobs)
    evidence.update(
        current_build_hooks={
            name: construction.describe_value(build.get(name))
            for name in (*live["hooks"], "compile_module_from_src")
        },
        current_cache_hook=construction.describe_value(cache.get("get_cache_manager")),
        current_backend_compile=construction.describe_value(
            backend.get("compile_module_from_src")
        ),
        current_knob_state={
            name: construction.describe_value(value)
            for name, value in current_state.items()
        },
    )
    if (
        build.get("compile_module_from_src") is not live["function"]
        or backend.get("compile_module_from_src") is not live["function"]
    ):
        raise ValueError("Current compilation alias differs from observed callable")
    if set(live["hooks"]) != {
        "_build",
        "_load_module_from_path",
        "platform_key",
        "get_cache_manager",
    }:
        raise ValueError("Construction hook inventory differs")
    for name, value in live["hooks"].items():
        namespace = cache if name == "get_cache_manager" else build
        if value is not namespace.get(name) or value is not build.get(name):
            raise ValueError("Observed construction hook differs from selected export")
        function = construction.source_function(namespace, name)
        member = (
            "triton/runtime/cache.py"
            if name == "get_cache_manager"
            else "triton/runtime/build.py"
        )
        if (
            function.__globals__ is not namespace
            or Path(function.__code__.co_filename).resolve() != witness.site / member
        ):
            raise ValueError("Construction hook defining source differs")
    if live["build_impl"] is not None or current_state["build_impl"] is not None:
        raise ValueError("Custom native build hook is unsupported")
    if (
        knobs is None
        or live["knobs"] is not knobs
        or build.get("knobs") is not knobs
        or cache.get("knobs") is not knobs
    ):
        raise ValueError("Construction knob module identity differs")
    observed_state = live["knob_state"]
    for name in ("build", "cache", "manager_descriptor"):
        if current_state[name] is not observed_state[name]:
            raise ValueError("Current knob object or descriptor differs")
    for state in (observed_state, current_state):
        if state["cache"] is None or state["manager_value"] is not None:
            raise ValueError("Custom cache-manager hook is unsupported")
        if not state["manager_present"] and state["manager_environment"] is not None:
            raise ValueError("Custom environment cache-manager hook is unsupported")
    descriptor = current_state["manager_descriptor"]
    if descriptor is not None:
        namespace = dynamic.dictionary(knobs)
        fields = dynamic.dictionary(descriptor)
        if (
            type(current_state["cache"]) is not namespace.get("cache_knobs")
            or type(descriptor) is not namespace.get("env_class")
            or fields
            != {
                "key": "TRITON_CACHE_MANAGER",
                "name": "manager_class",
                "type": "CacheManager",
            }
        ):
            raise ValueError("Cache-manager descriptor identity differs")
        for name in ("env_base.__get__", "env_base.transform", "env_class.get"):
            function = construction.source_function(namespace, name)
            if (
                function.__globals__ is not namespace
                or Path(function.__code__.co_filename).resolve()
                != witness.site / "triton/knobs.py"
            ):
                raise ValueError("Cache-manager descriptor defining source differs")


def utility_source(witness, call):
    """Bind the fixed utility source and its enclosing initializer."""
    local = witness.live[call["index"]]["locals"]
    source = local["src"]
    if type(source) is not str or local["name"] != "cuda_utils":
        raise ValueError("Generated source or module name differs")
    parent = witness.events[call["parent_call"]]
    if parent["function"] != "CudaUtils.__init__" or not parent["accepted"]:
        raise ValueError("CUDA utility construction parent differs")
    source_bytes = source.encode()
    source_pin = witness.source_pins["triton/backends/nvidia/driver.c"]
    if (
        len(source_bytes) != source_pin["bytes"]
        or hashlib.sha256(source_bytes).hexdigest() != source_pin["sha256"]
    ):
        raise ValueError("CUDA utility source differs from selected driver.c")
    return "cuda_utils", source_pin


def validate_request(witness, call, events, cache_root, source_validator):
    if not call["accepted"] or any(not event["accepted"] for event in events):
        raise ValueError("Construction contains refused observation events")
    local = witness.live[call["index"]]["locals"]
    name, source_pin = source_validator(witness, call)
    source = local["src"]
    manager = only_return(events, "get_cache_manager")
    platform = [
        row
        for row in witness.events[: manager["index"]]
        if row["event"] == "return"
        and row["function"] == "platform_key"
        and row["accepted"]
    ]
    if not platform or type(platform[-1].get("result")) is not str:
        raise ValueError("Captured platform_key result is missing")
    platform_value = platform[-1]["result"]
    key = hashlib.sha256((source + platform_value).encode()).hexdigest()
    cache_key = base64.b32encode(bytes.fromhex(key)).decode().rstrip("=")
    cache = witness.live[manager["index"]]["result"]
    cache_class = dynamic.dictionary(witness.modules.get(CACHE)).get("FileCacheManager")
    if type(cache) is not cache_class or manager["locals"]["key"] != key:
        raise ValueError("Actual cache manager class or input key differs")
    initialized = only_return(events, "FileCacheManager.__init__")
    if witness.live[initialized["index"]]["locals"].get("self") is not cache:
        raise ValueError("Cache initialization instance differs")
    if manager["locals"].get("cls") != construction.describe_value(cache_class):
        raise ValueError("Effective cache-manager hook differs")
    returned = only_return(events, "compile_module_from_src")
    result_local = witness.live[returned["index"]]["locals"]
    suffix = result_local["suffix"]
    if type(suffix) is not str or not suffix.endswith(".so") or "/" in suffix:
        raise ValueError("Unsupported Python extension suffix")
    expected = Path(cache_root) / cache_key / (name + suffix)
    cache_fields = returned["object_fields"]["cache"]
    if (
        cache_fields.get("key") != cache_key
        or cache_fields.get("cache_dir") != str(expected.parent)
        or result_local["cache"] is not cache
        or result_local["key"] != key
    ):
        raise ValueError("Observed cache identity or lexical namespace differs")
    request = {
        "name": name,
        "source_sha256": source_pin["sha256"],
        "source_bytes": source_pin["bytes"],
        "platform": platform_value,
        "key": key,
        "cache_key": cache_key,
        "suffix": suffix,
        "cache_root": str(Path(cache_root)),
        "cache_root_resolved": str(Path(cache_root).resolve()),
        "arguments": request_arguments(local),
        "path": str(expected),
        "source_pins": {
            member: dict(pin) for member, pin in witness.source_pins.items()
        },
    }
    return request, returned


def validate_one(witness, call, cache_root, creations, evidence, source_validator):
    events = children(witness.events, call)
    evidence["event_indices"] = [row["index"] for row in events]
    evidence["hooks"] = {}
    validate_hooks(witness, call, evidence["hooks"])
    request, returned = validate_request(
        witness, call, events, cache_root, source_validator
    )
    evidence["request"] = request
    get_file = only_return(events, "FileCacheManager.get_file")
    cache_path = get_file.get("result")
    available = [row for row in creations if row.get("request") == request]
    builds = [
        row
        for row in events
        if row["event"] == "return" and row["function"] == "_build"
    ]
    puts = [
        row
        for row in events
        if row["event"] == "return" and row["function"] == "FileCacheManager.put"
    ]
    if builds or puts:
        build = only_return(events, "_build")
        put = only_return(events, "FileCacheManager.put")
        build_call = witness.events[build["call_index"]]
        if (
            build.get("file", {}).get("status") != "ok"
            or put.get("file", {}).get("status") != "ok"
            or put.get("result") != request["path"]
            or any(
                build["file"][key] != put["file"][key] for key in ("sha256", "bytes")
            )
            or build["locals"].get("impl") is not None
            or type(build["locals"].get("cc_cmd")) is not list
            or build_call.get("input_file", {}).get("sha256")
            != request["source_sha256"]
            or build_call.get("input_file", {}).get("bytes") != request["source_bytes"]
            or put["locals"].get("data")
            != {key: build["file"][key] for key in ("sha256", "bytes")}
        ):
            raise ValueError("Native compilation and cache publication are incomplete")
        creation = {
            "request": request,
            "file": put["file"],
            "compiler_command": build["locals"]["cc_cmd"],
            "build_event": build["index"],
            "put_event": put["index"],
            "construction_event": call["index"],
        }
        creations.append(creation)
        evidence["creation"] = creation
    if cache_path is not None:
        evidence["warm_file"] = get_file.get("file")
        if cache_path != request["path"] or not any(
            same_file(get_file["file"], receipt["file"]) for receipt in available
        ):
            raise ValueError("Warm cache lacks a matching same-pair creation receipt")
    loads = [
        row
        for row in events
        if row["event"] == "return" and row["function"] == "_load_module_from_path"
    ]
    evidence["load_events"] = [row["index"] for row in loads]
    if len(loads) not in (1, 2):
        raise ValueError("Construction native load inventory differs")
    expected_builds = int(cache_path is None or len(loads) == 2)
    if len(builds) != expected_builds or len(puts) != expected_builds:
        raise ValueError("Source-defined cold or warm construction route is incomplete")
    if len(loads) == 2 and (
        loads[0].get("result") is not None
        or not loads[0]["index"]
        < builds[0]["index"]
        < puts[0]["index"]
        < loads[1]["index"]
    ):
        raise ValueError("Failed warm load and rebuild ordering differs")
    if any(
        row["locals"].get("name") != request["name"]
        or row["locals"].get("path") != request["path"]
        for row in loads
    ):
        raise ValueError("A native load attempt uses a different source or file")
    loaded = loads[-1]
    module = witness.live[returned["index"]]["result"]
    if (
        type(module) is not types.ModuleType
        or witness.live[loaded["index"]]["result"] is not module
        or loaded["locals"].get("name") != request["name"]
        or loaded["locals"].get("path") != request["path"]
        or not any(
            receipt["request"] == request
            and same_file(loaded.get("file", {}), receipt["file"])
            for receipt in creations
        )
    ):
        raise ValueError("Successful native load and creation linkage is incomplete")
    evidence["current_file"] = construction.file_identity(request["path"])
    if not same_file(loaded["file"], evidence["current_file"]):
        raise ValueError("Loaded generated file changed after construction")
    evidence.update(module_object_id=id(module), file=loaded["file"], accepted=True)
    return module


def collect(
    witness, cache_root, *, prior_creations=(), source_validator=utility_source
):
    """Retain valid creations independently of later load or numerical failures."""
    report = {
        "accepted": False,
        "constructions": [],
        "creations": list(prior_creations),
        "errors": [],
    }
    loaded = []
    try:
        witness.verify_sources()
    except Exception as error:  # noqa: BLE001 - keep raw construction receipts
        report["errors"].append(provenance.error(error))
    for call in witness.events:
        if call["event"] != "call" or call["function"] != "compile_module_from_src":
            continue
        evidence = {"call_index": call["index"], "accepted": False}
        report["constructions"].append(evidence)
        try:
            module = validate_one(
                witness,
                call,
                cache_root,
                report["creations"],
                evidence,
                source_validator,
            )
            loaded.append((module, evidence))
        except Exception as error:  # noqa: BLE001 - preserve later constructions
            evidence["error"] = provenance.error(error)
            report["errors"].append(evidence["error"])
    report["errors"].extend(witness.errors)
    report["accepted"] = bool(report["constructions"]) and not report["errors"]
    return report, loaded

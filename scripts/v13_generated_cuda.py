"""Finite live-module and native-mapping contract for generated cuda_utils."""

from __future__ import annotations

import importlib.machinery
import os
import types
from pathlib import Path

import v13_cuda_construction as construction
import v13_cuda_receipts as receipts
import v13_dynamic_modules as dynamic
import v13_provenance_probe as provenance

NAME = "cuda_utils"
BACKEND = "triton.backends.nvidia.driver"
DRIVER = "triton.runtime.driver"
FUNCTIONS = (
    "load_binary",
    "get_device_properties",
    "cuOccupancyMaxActiveClusters",
    "set_printf_fifo_size",
    "fill_tma_descriptor",
)
SOURCES = (
    "triton/backends/nvidia/driver.py",
    "triton/backends/nvidia/driver.c",
    "triton/runtime/build.py",
    "triton/runtime/cache.py",
    "triton/runtime/driver.py",
    "triton/knobs.py",
)
NATIVE_FUNCTION = types.BuiltinFunctionType


def mapped_files(text, cache_root):
    """Retain executable generated mappings and lexical device/inode evidence."""
    result = []
    root = Path(cache_root).resolve()
    for line in text.splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) != 6 or "x" not in fields[1] or not fields[5].startswith("/"):
            continue
        raw = fields[5]
        path = Path(raw.removesuffix(" (deleted)"))
        resolved = path.resolve()
        if ".so" not in path.name or not (
            resolved.is_relative_to(root) or path.name.startswith("cuda_utils")
        ):
            continue
        result.append(
            {
                "raw": line,
                "path": str(path),
                "resolved_path": str(resolved),
                "permissions": fields[1],
                "device": fields[3],
                "inode": fields[4],
                "deleted": raw.endswith(" (deleted)"),
            }
        )
    return result


def verify_module(module, evidence, loaded, *, name=NAME):
    fields = dynamic.dictionary(module)
    spec = dynamic.dictionary(fields.get("__spec__"))
    loader = spec.get("loader")
    loader_fields = dynamic.dictionary(loader)
    evidence.update(
        raw=dynamic.describe(module),
        loader_type=dynamic.type_name(loader),
        loader_fields={
            name: dynamic.scalar(loader_fields.get(name)) for name in ("name", "path")
        },
        module_loader_same=fields.get("__loader__") is loader,
        observed_return_same=any(value is module for value, _ in loaded),
    )
    if (
        type(module) is not types.ModuleType
        or type(loader) is not importlib.machinery.ExtensionFileLoader
        or not evidence["module_loader_same"]
        or not evidence["observed_return_same"]
        or fields.get("__name__") != name
        or spec.get("name") != name
        or loader_fields.get("name") != name
        or type(fields.get("__file__")) is not str
        or fields["__file__"] != spec.get("origin")
        or fields["__file__"] != loader_fields.get("path")
    ):
        raise ValueError("Generated module, native loader or lexical origin differs")
    evidence["file"] = construction.file_identity(fields["__file__"])
    matching = [item for value, item in loaded if value is module]
    if not all(receipts.same_file(evidence["file"], item["file"]) for item in matching):
        raise ValueError("Generated live module differs from its observed load file")


def verify_sources(witness, bind_file, evidence, *, members=SOURCES):
    for member in members:
        entry = {"member": member, "accepted": False}
        evidence.append(entry)
        path = witness.site / member
        try:
            entry["file"] = construction.file_identity(path)
            expected = witness.source_pins[member]
            entry["wheel"] = bind_file(path)
            if (
                any(
                    entry["file"].get(key) != expected[key]
                    for key in ("sha256", "bytes")
                )
                or not entry["wheel"]["valid"]
                or {owner["distribution"] for owner in entry["wheel"]["owners"]}
                != {"triton"}
            ):
                raise ValueError(
                    "Generated module selected source or wheel owner differs"
                )
            if member.endswith(".py"):
                name = member.removesuffix(".py").replace("/", ".")
                module = witness.modules.get(name)
                entry["module"] = dynamic.describe(module)
                if dynamic.ordinary_origin(module, name) != path:
                    raise ValueError("Generated module defining source path differs")
            entry["accepted"] = True
        except Exception as error:  # noqa: BLE001 - retain all source evidence
            entry["error"] = provenance.error(error)
    if not all(row["accepted"] for row in evidence):
        raise ValueError("Generated module source inventory is incomplete")


def verify_driver(witness, module, loaded, evidence):
    backend = witness.modules.get(BACKEND)
    runtime = witness.modules.get(DRIVER)
    backend_fields = dynamic.dictionary(backend)
    runtime_fields = dynamic.dictionary(runtime)
    configuration = runtime_fields.get("driver")
    config_fields = dynamic.dictionary(configuration)
    active = config_fields.get("_active")
    default = config_fields.get("_default")
    utility_class = backend_fields.get("CudaUtils")
    utility = dynamic.dictionary(active).get("utils")
    exports = dynamic.dictionary(module)
    evidence.update(
        configuration_type=dynamic.type_name(configuration),
        active_type=dynamic.type_name(active),
        default_type=dynamic.type_name(default),
        active_default_same=active is default,
        utility_type=dynamic.type_name(utility),
        utility_singleton_same=dynamic.dictionary(utility_class).get("instance")
        is utility,
        exports=[],
    )
    for name in FUNCTIONS:
        value = exports.get(name)
        evidence["exports"].append(
            {
                "name": name,
                "type": dynamic.type_name(value),
                "instance_export_same": dynamic.dictionary(utility).get(name) is value,
                "module": getattr(value, "__module__", None)
                if type(value) is NATIVE_FUNCTION
                else None,
                "name_same": type(value) is NATIVE_FUNCTION and value.__name__ == name,
                "owner_same": type(value) is NATIVE_FUNCTION
                and value.__self__ is module,
            }
        )
    tensor_map = exports.get("PyCUtensorMap")
    evidence["tensor_map"] = {
        "type": dynamic.type_name(tensor_map),
        "backend_export_same": backend_fields.get("PyCUtensorMap") is tensor_map,
        "name": vars(tensor_map).get("__module__")
        if type(tensor_map) is type
        else None,
    }
    classes = (
        (type(configuration), DRIVER, "DriverConfig", runtime),
        (type(active), BACKEND, "CudaDriver", backend),
        (type(utility), BACKEND, "CudaUtils", backend),
    )
    evidence["classes"] = []
    for cls, owner, name, defining in classes:
        path = witness.site / (owner.replace(".", "/") + ".py")
        evidence["classes"].append(
            dynamic.class_source(cls, owner, name, defining, path)
        )
        for method in vars(cls).values():
            if type(method) is staticmethod:
                method = method.__func__
            if type(
                method
            ) is types.FunctionType and method.__globals__ is not dynamic.dictionary(
                defining
            ):
                raise ValueError("Generated driver class defining globals differ")
    if (
        active is None
        or active is not default
        or not evidence["utility_singleton_same"]
        or any(
            not all(
                row[key] for key in ("instance_export_same", "name_same", "owner_same")
            )
            or row["module"] != NAME
            for row in evidence["exports"]
        )
        or type(tensor_map) is not type
        or tensor_map.__name__ != "PyCUtensorMap"
        or tensor_map.__module__ != "triton.backends.nvidia"
        or not evidence["tensor_map"]["backend_export_same"]
    ):
        raise ValueError("Live generated utility singleton or export ownership differs")
    constructions = []
    evidence["constructions"] = constructions
    for returned_module, record in loaded:
        call = witness.events[record["call_index"]]
        parent = witness.events[call["parent_call"]]
        returned = receipts.only_return(
            receipts.children(witness.events, parent), "CudaUtils.__init__"
        )
        live = witness.live[returned["index"]]["locals"]
        relation = {
            "call_index": parent["index"],
            "return_index": returned["index"],
            "instance_same": live.get("self") is utility,
            "module_same": live.get("mod") is returned_module,
        }
        constructions.append(relation)
        if not relation["instance_same"] or not relation["module_same"]:
            raise ValueError("Utility construction and live singleton differ")
    if not constructions or loaded[-1][0] is not module:
        raise ValueError("Utility registry differs from latest constructed extension")


def verify_mappings(rows, loaded, evidence):
    expected = {item["file"]["path"]: item["file"] for _, item in loaded}
    evidence["expected_paths"] = sorted(expected)
    evidence["rows"] = rows
    if not expected or {row["path"] for row in rows} != set(expected):
        raise ValueError("Generated executable mapping census differs")
    for row in rows:
        identity = expected[row["path"]]
        major, minor = row["device"].split(":")
        if (
            row["deleted"]
            or row["resolved_path"] != identity["resolved_path"]
            or int(row["inode"]) != identity["inode"]
            or (int(major, 16), int(minor, 16))
            != (os.major(identity["device"]), os.minor(identity["device"]))
        ):
            raise ValueError("Generated mapping deletion or file identity differs")


def observe(witness, cache_root, maps, bind_file, *, prior_creations=()):
    """Record all available evidence and validate without accessing driver properties."""
    report = {
        "accepted": False,
        "sources": [],
        "module": {},
        "driver": {},
        "mappings": {},
        "errors": [],
    }
    module = witness.modules.get(NAME)
    report["module"]["raw"] = dynamic.describe(module)
    report["construction"], loaded = receipts.collect(
        witness, cache_root, prior_creations=prior_creations
    )
    rows = mapped_files(maps, cache_root)
    report["mappings"]["rows"] = rows
    checks = (
        lambda: verify_sources(witness, bind_file, report["sources"]),
        lambda: verify_module(module, report["module"], loaded),
        lambda: verify_driver(witness, module, loaded, report["driver"]),
        lambda: verify_mappings(rows, loaded, report["mappings"]),
    )
    for check in checks:
        try:
            check()
        except Exception as error:  # noqa: BLE001 - keep independent boundary evidence
            report["errors"].append(provenance.error(error))
    if witness.installed:
        try:
            witness.check_callback()
        except Exception as error:  # noqa: BLE001 - retain callback replacement evidence
            report["errors"].append(provenance.error(error))
    elif not witness.restored:
        report["errors"].append(
            {"message": "Construction callback lifecycle is incomplete"}
        )
    report["accepted"] = report["construction"]["accepted"] and not report["errors"]
    return report

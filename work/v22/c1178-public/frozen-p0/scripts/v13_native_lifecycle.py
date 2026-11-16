"""T049 CPU component retaining native exports across extension reloads."""

from __future__ import annotations

import copy
import ctypes
import importlib.machinery
import types
from pathlib import Path

import v13_cuda_construction as construction
import v13_cuda_receipts as receipts
import v13_dynamic_modules as dynamic
import v13_generated_cuda as utility
import v13_launcher_construction as launcher


class DlInfo(ctypes.Structure):
    _fields_ = [
        ("filename", ctypes.c_char_p),
        ("base", ctypes.c_void_p),
        ("symbol", ctypes.c_char_p),
        ("address", ctypes.c_void_p),
    ]


def native_location(address):
    """Bind an actual native address to the library loaded by this process."""
    resolver = ctypes.CDLL(None).dladdr
    resolver.argtypes = (ctypes.c_void_p, ctypes.POINTER(DlInfo))
    resolver.restype = ctypes.c_int
    information = DlInfo()
    if not resolver(address, ctypes.byref(information)) or not information.filename:
        raise ValueError("Native address has no loaded library owner")
    return {
        "address": address,
        "image_base": information.base,
        "path": str(Path(information.filename.decode()).resolve()),
    }


def export_record(value, name, module_name):
    if type(value) is types.BuiltinFunctionType:
        if value.__name__ != name or value.__module__ != module_name:
            raise ValueError("Native export name or module differs")
        if type(value.__self__) is not types.ModuleType:
            raise ValueError("Native export owner is unsupported")
        pointer = ctypes.pythonapi.PyCFunction_GetFunction
        pointer.argtypes = (ctypes.py_object,)
        pointer.restype = ctypes.c_void_p
        return {
            "kind": "function",
            "object_id": id(value),
            "name": value.__name__,
            "module": value.__module__,
            "owner_id": id(value.__self__),
            "native": native_location(pointer(value)),
        }
    if type(value) is type and name == "PyCUtensorMap":
        if value.__module__ != "triton.backends.nvidia" or value.__name__ != name:
            raise ValueError("Computed native tensor-map metadata differs")
        return {
            "kind": "static_type",
            "object_id": id(value),
            "dictionary_module": vars(value).get("__module__"),
            "computed_module": value.__module__,
            "computed_name": value.__name__,
            "native": native_location(id(value)),
        }
    raise ValueError("Unsupported generated native export")


def module_record(module, name):
    fields = dynamic.dictionary(module)
    spec = dynamic.dictionary(fields.get("__spec__"))
    loader = spec.get("loader")
    loader_fields = dynamic.dictionary(loader)
    path = fields.get("__file__")
    if (
        type(module) is not types.ModuleType
        or fields.get("__name__") != name
        or type(loader) is not importlib.machinery.ExtensionFileLoader
        or fields.get("__loader__") is not loader
        or type(path) is not str
        or spec.get("origin") != path
        or spec.get("name") != name
        or loader_fields.get("path") != path
        or loader_fields.get("name") != name
    ):
        raise ValueError("Generated native module metadata differs")
    return {
        "object_id": id(module),
        "dictionary_id": id(fields),
        "name": name,
        "file": path,
        "spec_id": id(fields["__spec__"]),
        "loader_id": id(loader),
    }


class NativeLedger:
    """Retain each source-bound native load and every retained launcher."""

    def __init__(
        self, registry, source_functions, source_pins, *, globals_bindings=None
    ):
        self.registry = registry
        self.source_functions = dict(source_functions)
        self.source_pins = dict(source_pins)
        self.function_bindings = {
            name: (function.__code__, function.__globals__)
            for name, function in self.source_functions.items()
        }
        self.globals_bindings = globals_bindings or {}
        self.events = []
        self.loads = []
        self.live_loads = []
        self.retained = []
        self.live_retained = []
        self.verify_sources()

    def verify_sources(self):
        for path, expected in self.source_pins.items():
            actual = construction.file_identity(path)
            if any(actual[key] != expected[key] for key in ("sha256", "bytes")):
                raise ValueError("Native lifecycle selected source changed")
        for name, function in self.source_functions.items():
            code, namespace = self.function_bindings[name]
            if (
                function.__code__ is not code
                or function.__globals__ is not namespace
                or namespace.get(name) is not function
                or str(Path(code.co_filename).resolve()) not in self.source_pins
            ):
                raise ValueError("Native lifecycle source callable changed")
        for name, bindings in self.globals_bindings.items():
            namespace = self.source_functions[name].__globals__
            for key, value in bindings.items():
                if namespace.get(key) is not value:
                    raise ValueError("Native lifecycle source global changed")

    def observe_return(self, frame, value):
        """Accept an actual selected frame return; transport is a separate component."""
        self.verify_sources()
        selected = [
            name
            for name, function in self.source_functions.items()
            if frame.f_code is function.__code__
            and frame.f_globals is function.__globals__
        ]
        if len(selected) != 1:
            raise ValueError("Native lifecycle return has no selected source owner")
        name = selected[0]
        local = frame.f_locals
        index = len(self.events)
        if name == "_load_module_from_path":
            row = self.capture_load(
                value, local["path"], local["name"], event_index=index
            )
            event = {"kind": "load", "load_index": row["load_index"]}
        elif name == "wrap_handle_tensordesc":
            matches = [
                i
                for i, load in enumerate(self.live_loads)
                if load["exports"].get("launch") is local["launcher"]
            ]
            if not matches:
                raise ValueError("Wrapper return refers to an uncaptured export")
            self.capture_retained(
                matches[-1],
                local["launcher"],
                value,
                local["signature"],
                local["tensordesc_meta"],
                event_index=index,
            )
            event = {"kind": "retained", "retained_index": len(self.retained) - 1}
        else:
            raise ValueError("Unsupported native lifecycle return")
        self.events.append(
            {
                "index": index,
                "source": name,
                "code_id": id(frame.f_code),
                "globals_id": id(frame.f_globals),
                "inner_code_ids": [
                    id(code)
                    for code in frame.f_code.co_consts
                    if type(code) is types.CodeType and code.co_name == "inner"
                ],
                **event,
            }
        )

    def capture_load(self, module, path, name, *, event_index):
        self.verify_sources()
        if name not in (utility.NAME, launcher.NAME):
            raise ValueError("Unexpected generated native module")
        exports = ("launch",)
        if name == utility.NAME:
            exports = (*utility.FUNCTIONS, "PyCUtensorMap")
        state = module_record(module, name)
        if (
            name in self.registry
            and self.registry[name] is not module
            and not any(
                self.registry[name] is live["module"] for live in self.live_loads
            )
        ):
            raise ValueError("Native registry references an uncaptured module")
        fingerprint = construction.file_identity(path)
        if state["file"] != str(path):
            raise ValueError("Native load returned a different file")
        namespace = vars(module)
        native_names = {
            key
            for key, value in namespace.items()
            if type(value) in (types.BuiltinFunctionType, type)
        }
        if native_names != set(exports):
            raise ValueError("Native export inventory differs")
        records = {}
        live_exports = {}
        for export in exports:
            value = namespace[export]
            record = export_record(value, export, name)
            if record["native"]["path"] != fingerprint["resolved_path"]:
                raise ValueError("Native address belongs to another load file")
            earlier = [
                row
                for row in self.loads
                if row["name"] == name
                and row["exports"][export]["object_id"] == id(value)
            ]
            origin = len(self.loads)
            if earlier:
                first = earlier[0]
                if (
                    not receipts.same_file(first["file"], fingerprint)
                    or {
                        key: value
                        for key, value in first["exports"][export].items()
                        if key != "origin_load"
                    }
                    != record
                ):
                    raise ValueError("Reused native export changed its file or owner")
                origin = first["load_index"]
            elif record["kind"] == "function" and value.__self__ is not module:
                raise ValueError("Native export alias has no captured original owner")
            records[export] = record | {"origin_load": origin}
            live_exports[export] = value
        row = {
            "load_index": len(self.loads),
            "event_index": event_index,
            "name": name,
            "module": state,
            "file": fingerprint,
            "exports": records,
            "registry_id": id(self.registry.get(name)),
            "registry_present": name in self.registry,
        }
        self.loads.append(row)
        self.live_loads.append(
            {
                "module": module,
                "exports": live_exports,
                "registry": self.registry.get(name),
            }
        )
        return row

    def wrapper_record(self, actual, native, signature, metadata):
        indices = {
            index
            for index, value in enumerate(signature.values())
            if type(value) is str and value.startswith("tensordesc")
        }
        if not indices:
            if actual is not native:
                raise ValueError("Direct retained launcher differs from native export")
            return {"kind": "direct", "object_id": id(actual), "native_id": id(native)}
        wrapper = self.source_functions["wrap_handle_tensordesc"]
        codes = [
            code
            for code in wrapper.__code__.co_consts
            if type(code) is types.CodeType and code.co_name == "inner"
        ]
        if (
            type(actual) is not types.FunctionType
            or len(codes) != 1
            or actual.__code__ is not codes[0]
            or actual.__globals__ is not wrapper.__globals__
        ):
            raise ValueError("Retained descriptor wrapper source differs")
        closure = dict(
            zip(
                actual.__code__.co_freevars,
                (cell.cell_contents for cell in actual.__closure__),
                strict=True,
            )
        )
        expected_metadata = metadata or [None] * len(indices)
        if (
            set(closure) != {"launcher", "tensordesc_indices", "tensordesc_meta"}
            or closure["launcher"] is not native
            or type(closure["tensordesc_indices"]) is not set
            or closure["tensordesc_indices"] != indices
            or launcher.typed_value(closure["tensordesc_meta"])
            != launcher.typed_value(expected_metadata)
        ):
            raise ValueError("Retained descriptor wrapper closure differs")
        return {
            "kind": "descriptor",
            "object_id": id(actual),
            "native_id": id(native),
            "code_id": id(actual.__code__),
            "globals_id": id(actual.__globals__),
            "indices": sorted(indices),
            "metadata": launcher.typed_value(expected_metadata),
        }

    def capture_retained(
        self, load_index, native, actual, signature, metadata, *, event_index
    ):
        self.verify_sources()
        captured = self.live_loads[load_index]["exports"].get("launch")
        if native is not captured:
            raise ValueError("Retained launcher has an uncaptured native export")
        record = {
            "load_index": load_index,
            "event_index": event_index,
            "signature": launcher.typed_value(signature),
            "metadata": launcher.typed_value(metadata),
            "wrapper": self.wrapper_record(actual, native, signature, metadata),
        }
        self.retained.append(record)
        self.live_retained.append((actual, native, signature, metadata))
        return record

    def verify(self, mappings):
        self.verify_sources()
        latest_objects = {}
        latest_names = {}
        files = {}
        for row, live in zip(self.loads, self.live_loads, strict=True):
            if not receipts.same_file(
                row["file"], construction.file_identity(row["file"]["path"])
            ):
                raise ValueError("Captured native load file changed")
            for name, value in live["exports"].items():
                expected = {
                    key: item
                    for key, item in row["exports"][name].items()
                    if key != "origin_load"
                }
                if export_record(value, name, row["name"]) != expected:
                    raise ValueError("Retained native export identity changed")
            latest_objects[id(live["module"])] = (row, live)
            latest_names[row["name"]] = (row, live)
            files[row["file"]["resolved_path"]] = row["file"]
        for row, live in latest_objects.values():
            module = live["module"]
            if module_record(module, row["name"]) != row["module"]:
                raise ValueError("Live native module differs from its latest load")
            native_names = {
                key
                for key, value in vars(module).items()
                if type(value) in (types.BuiltinFunctionType, type)
            }
            if native_names != set(live["exports"]):
                raise ValueError("Live native export inventory differs")
            for name, value in live["exports"].items():
                if vars(module).get(name) is not value:
                    raise ValueError("Live native export differs from its latest load")
        for name, (row, live) in latest_names.items():
            if (name in self.registry) != row["registry_present"] or self.registry.get(
                name
            ) is not live["registry"]:
                raise ValueError("Current native registry identity differs")
        observed = set()
        for mapping in mappings:
            path = mapping["resolved_path"]
            if (
                mapping.get("deleted")
                or path not in files
                or mapping.get("path") != path
            ):
                raise ValueError("Uncaptured or deleted native mapping")
            file = files[path]
            if (
                mapping.get("device") != file["device"]
                or mapping.get("inode") != file["inode"]
            ):
                raise ValueError("Native mapping file identity differs")
            observed.add(path)
        if observed != set(files):
            raise ValueError("Native mapping census is incomplete")
        for row, live in zip(self.retained, self.live_retained, strict=True):
            actual, native, signature, metadata = live
            if (
                launcher.typed_value(signature) != row["signature"]
                or launcher.typed_value(metadata) != row["metadata"]
                or self.wrapper_record(actual, native, signature, metadata)
                != row["wrapper"]
                or native is not self.live_loads[row["load_index"]]["exports"]["launch"]
            ):
                raise ValueError("Retained launcher metadata or ownership changed")
        result = {
            "accepted": True,
            "events": copy.deepcopy(self.events),
            "loads": copy.deepcopy(self.loads),
            "retained": copy.deepcopy(self.retained),
            "mappings": copy.deepcopy(mappings),
        }
        validate_records(result)
        return result


def validate_records(report):
    """Check serialized load/retention links without consulting mutable modules."""
    if report.get("accepted") is not True:
        raise ValueError("Native lifecycle report was not accepted")
    loads = report["loads"]
    events = report["events"]
    retained = report["retained"]
    if not loads or len(events) != len(loads) + len(retained):
        raise ValueError("Incomplete native lifecycle event census")
    module_names = {}
    source_bindings = {}
    export_origins = {}
    load_events, retained_events = set(), set()
    for index, event in enumerate(events):
        if event["index"] != index:
            raise ValueError("Native lifecycle event order differs")
        binding = (event["code_id"], event["globals_id"])
        if (
            any(type(item) is not int or item <= 0 for item in binding)
            or source_bindings.setdefault(event["source"], binding) != binding
        ):
            raise ValueError("Native lifecycle source identity differs")
        if event["kind"] == "load":
            number = event["load_index"]
            if number in load_events or number != len(load_events):
                raise ValueError("Native load event is lost or repeated")
            load_events.add(number)
            row = loads[number]
            if row["load_index"] != number or row["event_index"] != index:
                raise ValueError("Native load event link differs")
            if event["source"] != "_load_module_from_path":
                raise ValueError("Native load source differs")
            name = row["name"]
            expected = (
                {"launch"}
                if name == launcher.NAME
                else set(utility.FUNCTIONS) | {"PyCUtensorMap"}
            )
            if (
                name not in (launcher.NAME, utility.NAME)
                or set(row["exports"]) != expected
            ):
                raise ValueError("Native export inventory differs")
            module = row["module"]
            file = row["file"]
            valid_file(file)
            for key in ("object_id", "dictionary_id", "spec_id", "loader_id"):
                positive_identity(module[key])
            if module["name"] != name or module["file"] != file["path"]:
                raise ValueError("Native module and file differ")
            module_names[module["object_id"]] = name
            if row["registry_present"] and module_names.get(row["registry_id"]) != name:
                raise ValueError("Registry module has no captured load")
            for label, export in row["exports"].items():
                positive_identity(export["object_id"])
                positive_identity(export["native"]["address"])
                positive_identity(export["native"]["image_base"])
                if export["native"]["address"] < export["native"]["image_base"]:
                    raise ValueError("Native address precedes its image base")
                origin = export["origin_load"]
                identity = export["object_id"]
                first = export_origins.setdefault(identity, number)
                if origin != first or origin > number:
                    raise ValueError("Native alias lacks its first observed origin")
                if export["native"]["path"] != file["resolved_path"]:
                    raise ValueError("Native export address/file differs")
                if origin < number:
                    original = loads[origin]
                    if (
                        original["name"] != name
                        or not receipts.same_file(original["file"], file)
                        or original["exports"].get(label) != export
                    ):
                        raise ValueError(
                            "Native alias changed its file or original export"
                        )
                elif (
                    export["kind"] == "function"
                    and export["owner_id"] != module["object_id"]
                ):
                    raise ValueError("New native export has an uncaptured owner")
                if export["kind"] == "function":
                    if export["name"] != label or export["module"] != name:
                        raise ValueError("Native function metadata differs")
                elif export["kind"] == "static_type":
                    if (
                        label != "PyCUtensorMap"
                        or export["computed_name"] != label
                        or export["computed_module"] != "triton.backends.nvidia"
                    ):
                        raise ValueError("Native type metadata differs")
                else:
                    raise ValueError("Unrecognized native export kind")
        elif event["kind"] == "retained":
            number = event["retained_index"]
            if number in retained_events or number != len(retained_events):
                raise ValueError("Retained event is lost or repeated")
            retained_events.add(number)
            row = retained[number]
            if row["event_index"] != index or row["load_index"] not in load_events:
                raise ValueError("Retained event lacks a preceding load")
            if event["source"] != "wrap_handle_tensordesc":
                raise ValueError("Retained wrapper source differs")
            export = loads[row["load_index"]]["exports"].get("launch")
            wrapper = row["wrapper"]
            positive_identity(wrapper["object_id"])
            signature = untyped(row["signature"])
            metadata = untyped(row["metadata"])
            if type(signature) is not dict:
                raise ValueError("Retained signature must be a typed dictionary")
            indices = [
                i
                for i, value in enumerate(signature.values())
                if type(value) is str and value.startswith("tensordesc")
            ]
            if not export or wrapper["native_id"] != export["object_id"]:
                raise ValueError("Retained native link differs")
            if wrapper["kind"] == "direct":
                if indices or wrapper["object_id"] != export["object_id"]:
                    raise ValueError("Direct retained native identity differs")
            elif wrapper["kind"] == "descriptor":
                positive_identity(wrapper["code_id"])
                positive_identity(wrapper["globals_id"])
                if (
                    not indices
                    or wrapper["indices"] != indices
                    or wrapper["globals_id"] != event["globals_id"]
                    or event["inner_code_ids"] != [wrapper["code_id"]]
                    or wrapper["metadata"]
                    != launcher.typed_value(metadata or [None] * len(indices))
                ):
                    raise ValueError("Descriptor wrapper source or typed inputs differ")
            else:
                raise ValueError("Unknown retained wrapper kind")
        else:
            raise ValueError("Unknown native lifecycle event")
    files = {row["file"]["resolved_path"]: row["file"] for row in loads}
    seen = set()
    for mapping in report["mappings"]:
        path = mapping["resolved_path"]
        if (
            path not in files
            or mapping["path"] != path
            or mapping["deleted"]
            or mapping["device"] != files[path]["device"]
            or mapping["inode"] != files[path]["inode"]
        ):
            raise ValueError("Native serialized mapping identity differs")
        seen.add(path)
    if seen != set(files):
        raise ValueError("Native serialized mapping census is incomplete")
    return {"accepted": True, "loads": len(loads), "retained": len(retained)}


def positive_identity(value):
    if type(value) is not int or value <= 0:
        raise ValueError("Native identity must be a positive integer")


def valid_file(file):
    if (
        file.get("status") != "ok"
        or file.get("stable_during_read") is not True
        or type(file.get("sha256")) is not str
        or len(file["sha256"]) != 64
        or any(character not in "0123456789abcdef" for character in file["sha256"])
        or type(file.get("bytes")) is not int
        or file["bytes"] <= 0
        or type(file.get("path")) is not str
        or not Path(file["path"]).is_absolute()
        or type(file.get("resolved_path")) is not str
        or not Path(file["resolved_path"]).is_absolute()
    ):
        raise ValueError("Native file fingerprint is incomplete or unstable")
    positive_identity(file["inode"])
    positive_identity(file["device"])


def untyped(record):
    """Decode only the existing finite metadata schema and require canonical form."""
    kind = record["type"]
    if kind in ("NoneType", "bool", "int", "str"):
        value = record["value"]
        if type(value).__name__ != kind:
            raise ValueError("Native metadata scalar type differs")
    elif kind == "float":
        value = float.fromhex(record["hex"])
    elif kind in ("list", "tuple"):
        values = [untyped(item) for item in record["values"]]
        value = tuple(values) if kind == "tuple" else values
    elif kind == "dict":
        entries = [(untyped(key), untyped(item)) for key, item in record["entries"]]
        value = dict(entries)
        if len(value) != len(entries):
            raise ValueError("Native metadata dictionary repeats a key")
    else:
        raise ValueError("Unsupported native metadata type")
    if launcher.typed_value(value) != record:
        raise ValueError("Native metadata is not canonical")
    return value

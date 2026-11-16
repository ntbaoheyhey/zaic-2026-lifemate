"""Passive, source-bound construction evidence for generated Triton launchers."""

from __future__ import annotations

import hashlib
from typing import ClassVar

import v13_cuda_construction as construction
import v13_cuda_receipts as receipts
import v13_dynamic_modules as dynamic
import v13_provenance_probe as provenance

NAME = "__triton_launcher"
BACKEND = "triton.backends.nvidia.driver"
COMPILER = "triton.compiler.compiler"
DRIVER_MEMBER = "triton/backends/nvidia/driver.py"
COMPILER_MEMBER = "triton/compiler/compiler.py"
FUNCTIONS = (
    "CudaLauncher.__init__",
    "make_launcher",
    "wrap_handle_tensordesc",
    "CompiledKernel._init_handles",
)


def typed_value(value, *, allow_opaque=False):
    """Preserve container order and scalar types without invoking user methods."""
    kind = type(value)
    if value is None or kind in (bool, int, str):
        return {"type": kind.__name__, "value": value}
    if kind is float:
        return {"type": "float", "hex": value.hex()}
    if kind in (list, tuple):
        return {
            "type": kind.__name__,
            "values": [typed_value(item, allow_opaque=allow_opaque) for item in value],
        }
    if kind is dict:
        return {
            "type": "dict",
            "entries": [
                [typed_value(key), typed_value(item, allow_opaque=allow_opaque)]
                for key, item in value.items()
            ],
        }
    if allow_opaque:
        return {"type": "opaque", "identity": construction.describe_value(value)}
    raise ValueError("Unsupported required launcher metadata value")


def field(value, name, default=None):
    """Read instance fields and source-defined namedtuple slots without properties."""
    namespace = dynamic.dictionary(value)
    if name in namespace:
        return namespace[name]
    fields = dynamic.dictionary(type(value)).get("_fields")
    if isinstance(value, tuple) and type(fields) is tuple and name in fields:
        return tuple.__getitem__(value, fields.index(name))
    return default


def source_digest(value):
    if type(value) is not str:
        raise ValueError("Generated launcher source must be text")
    raw = value.encode()
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def verify_callable(witness, event):
    """Recheck the current defining export against the originally observed call."""
    name = event["member"].removesuffix(".py").replace("/", ".")
    namespace = dynamic.dictionary(witness.modules.get(name))
    function = construction.source_function(namespace, event["function"])
    if (
        function is not witness.live[event["index"]]["function"]
        or function.__globals__ is not namespace
        or id(function.__code__) != event["code_id"]
    ):
        raise ValueError("Current launcher callable differs from observed source")


class LauncherWitness(construction.ConstructionWitness):
    """Extend the accepted utility lifecycle with the finite launcher call set."""

    calls: ClassVar[dict] = {
        **construction.CALLS,
        DRIVER_MEMBER: (*construction.CALLS[DRIVER_MEMBER], *FUNCTIONS[:3]),
        COMPILER_MEMBER: ("CompiledKernel._init_handles",),
    }
    local_names = (
        *construction.LOCAL_NAMES,
        "metadata",
        "signature",
        "constants",
        "tensordesc_meta",
        "launcher",
    )

    def write_event(self, record):
        if record["accepted"] and record["function"] in FUNCTIONS:
            try:
                self.capture_launcher(record)
            except Exception as error:  # noqa: BLE001 - retain original call behavior
                record["accepted"] = False
                record["error"] = provenance.error(error)
                self.errors.append(record["error"])
        super().write_event(record)

    def capture_launcher(self, record):
        live = self.live[record["index"]]
        local = live["locals"]
        detail = {}
        record["launcher"] = detail
        for name in ("signature", "tensordesc_meta", "constants"):
            if name in local:
                detail[name] = typed_value(
                    local[name], allow_opaque=name == "constants"
                )
        if record["function"] == "CudaLauncher.__init__":
            backend = dynamic.dictionary(self.modules.get(BACKEND))
            live["tensor_map"] = backend.get("PyCUtensorMap")
            detail["tensor_map"] = construction.describe_value(live["tensor_map"])
            if record["event"] == "call":
                source = local["src"]
                constants = field(source, "constants", {})
                signature = field(source, "signature")
                argument_names = field(field(source, "fn"), "arg_names")
                if type(constants) is not dict or type(signature) is not dict:
                    raise ValueError("Launcher source dictionaries are unavailable")
                detail["source"] = {
                    "object": construction.describe_value(source),
                    "signature": typed_value(signature),
                    "constants": typed_value(constants, allow_opaque=True),
                    "argument_names": typed_value(argument_names),
                    "tensordesc_meta": typed_value(
                        field(local["metadata"], "tensordesc_meta")
                    ),
                }
                converted = {}
                for key, value in constants.items():
                    if type(key) is str:
                        if type(argument_names) is not list:
                            raise ValueError("Launcher argument names are unavailable")
                        key = (argument_names.index(key),)
                    converted[key] = value
                detail["converted_constants"] = typed_value(
                    converted, allow_opaque=True
                )
            elif type(local.get("src")) is str:
                record["locals"]["src"] = source_digest(local["src"])
        if (
            record["function"] == "make_launcher"
            and record["event"] == "return"
            and live["result"] is not None
        ):
            record["result"] = source_digest(live["result"])


def constructor_events(witness, call):
    parent_index = call.get("parent_call")
    if type(parent_index) is not int:
        raise ValueError("Generated launcher has no observed constructor")
    parent = witness.events[parent_index]
    if (
        parent["function"] != "CudaLauncher.__init__"
        or parent["event"] != "call"
        or not parent["accepted"]
    ):
        raise ValueError("Generated launcher construction parent differs")
    verify_callable(witness, parent)
    return parent, receipts.children(witness.events, parent)


def launcher_source(witness, call):
    """Link source generation to the unmodified compilation call in one constructor."""
    local = witness.live[call["index"]]["locals"]
    if local.get("name") == "cuda_utils":
        return receipts.utility_source(witness, call)
    if local.get("name") != NAME:
        raise ValueError("Unknown generated host extension")
    parent, events = constructor_events(witness, call)
    generated = receipts.only_return(events, "make_launcher")
    generation_call = witness.events[generated["call_index"]]
    verify_callable(witness, generation_call)
    if generation_call.get("parent_call") != parent["index"]:
        raise ValueError("Launcher source generation belongs to another constructor")
    source = local.get("src")
    if source is not witness.live[generated["index"]]["result"]:
        raise ValueError("Compiled launcher source differs from observed generation")
    captured = parent["launcher"]
    generation = generation_call["launcher"]
    original = witness.live[parent["index"]]["locals"]
    source_object = original["src"]
    current_source = {
        "object": construction.describe_value(source_object),
        "signature": typed_value(field(source_object, "signature")),
        "constants": typed_value(
            field(source_object, "constants", {}), allow_opaque=True
        ),
        "argument_names": typed_value(field(field(source_object, "fn"), "arg_names")),
        "tensordesc_meta": typed_value(field(original["metadata"], "tensordesc_meta")),
    }
    if (
        current_source != captured["source"]
        or generation["signature"] != captured["source"]["signature"]
        or generation["constants"] != captured["converted_constants"]
        or generation["tensordesc_meta"] != captured["source"]["tensordesc_meta"]
    ):
        raise ValueError("Launcher generation arguments differ from source metadata")
    tensor_map = witness.live[parent["index"]]["tensor_map"]
    backend = dynamic.dictionary(witness.modules.get(BACKEND))
    utility = dynamic.dictionary(witness.modules.get("cuda_utils"))
    if (
        tensor_map is None
        or tensor_map is not backend.get("PyCUtensorMap")
        or tensor_map is not utility.get("PyCUtensorMap")
    ):
        raise ValueError("Launcher template CUDA tensor-map dependency differs")
    return NAME, source_digest(source)

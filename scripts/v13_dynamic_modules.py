"""Finite Torch 2.11 dynamic-module evidence; never import or call public code."""

from __future__ import annotations

import inspect
import types
from pathlib import Path

BACKENDS = {
    "torch.backends": ("GenericModule", "torch/backends/__init__.py"),
    "torch.backends.cudnn": ("CudnnModule", "torch/backends/cudnn/__init__.py"),
    "torch.backends.cudnn.rnn": ("CudnnRNNModule", "torch/backends/cudnn/rnn.py"),
    "torch.backends.miopen": ("MiopenModule", "torch/backends/miopen/__init__.py"),
    "torch.backends.mkldnn": ("MkldnnModule", "torch/backends/mkldnn/__init__.py"),
    "torch.backends.opt_einsum": (
        "OptEinsumModule",
        "torch/backends/opt_einsum/__init__.py",
    ),
    "torch.backends.quantized": (
        "QuantizedEngine",
        "torch/backends/quantized/__init__.py",
    ),
}
DISPATCHERS = {
    "torch.ops": ("torch._ops", "_Ops", "ops", "_ops.py"),
    "torch.classes": ("torch._classes", "_Classes", "classes", "_classes.py"),
}
EXTENSIONS = frozenset(
    "torch._C." + name
    for name in (
        "_autograd",
        "_distributed_autograd",
        "_distributed_c10d",
        "_distributed_rpc",
    )
)
NAMES = frozenset(BACKENDS) | frozenset(DISPATCHERS) | EXTENSIONS


def dictionary(value):
    """Bypass dynamic __getattr__/__getattribute__ on observed objects."""
    try:
        return object.__getattribute__(value, "__dict__")
    except (AttributeError, TypeError):
        return {}


def type_name(value):
    cls = type(value)
    return {"module": cls.__module__, "qualname": cls.__qualname__}


def scalar(value):
    return (
        value
        if value is None or type(value) in (str, int, bool)
        else {"type": type_name(value)}
    )


def describe(module):
    """Capture raw fields first, including missing versus explicit None."""
    fields = dictionary(module)
    spec = fields.get("__spec__")
    raw = dictionary(spec)
    return {
        "name": scalar(fields.get("__name__")),
        "type": type_name(module),
        "file_present": "__file__" in fields,
        "file": scalar(fields.get("__file__")),
        "static_file": scalar(inspect.getattr_static(module, "__file__", None)),
        "spec_present": "__spec__" in fields,
        "spec": None
        if spec is None
        else {
            "type": type_name(spec),
            "name": scalar(raw.get("name")),
            "origin": scalar(raw.get("origin")),
            "loader_type": type_name(raw.get("loader")),
        },
    }


def ordinary_origin(module, expected_name=None):
    fields = dictionary(module)
    origin = fields.get("__file__")
    spec = fields.get("__spec__")
    raw = dictionary(spec)
    if (
        not isinstance(origin, str)
        or not origin
        or not isinstance(raw.get("origin"), str)
    ):
        raise ValueError("Module/spec origins missing")
    path = Path(origin).resolve()
    if Path(raw["origin"]).resolve() != path:
        raise ValueError("Module/spec origins differ")
    if expected_name is not None and (
        fields.get("__name__") != expected_name or raw.get("name") != expected_name
    ):
        raise ValueError("Defining module/spec names differ")
    return path


def class_source(cls, module_name, class_name, defining_module, path):
    """Bind the actual class export and its defined Python method source paths."""
    if (
        not isinstance(cls, type)
        or cls is not dictionary(defining_module).get(class_name)
        or cls.__module__ != module_name
        or cls.__qualname__ != class_name
    ):
        raise ValueError("Dynamic class identity differs")
    methods = []
    for name, value in vars(cls).items():
        values = [value]
        if isinstance(value, (staticmethod, classmethod)):
            values = [value.__func__]
        elif isinstance(value, property):
            values = [value.fget, value.fset, value.fdel]
        for function in values:
            if isinstance(function, types.FunctionType):
                if (
                    function.__module__ != module_name
                    or Path(function.__code__.co_filename).resolve() != path
                ):
                    raise ValueError("Dynamic class implementation origin differs")
                methods.append(name)
    return {
        "module": module_name,
        "qualname": class_name,
        "method_names": sorted(set(methods)),
    }


def bind(name, module, modules, site, bind_file, evidence):
    """Validate one explicitly reviewed object; caller preserves evidence on errors."""
    fields = dictionary(module)
    evidence.update(raw=describe(module), bindings=[], kind="unknown_dynamic")
    if name in BACKENDS:
        evidence["kind"] = "backend_proxy"
        class_name, member = BACKENDS[name]
        retained = fields.get("m")
        evidence["retained"] = describe(retained)
    elif name in DISPATCHERS:
        evidence["kind"] = "dispatcher_singleton"
        defining_name, class_name, attribute, pseudo = DISPATCHERS[name]
        defining = modules.get(defining_name)
        evidence["defining_module"] = describe(defining)
        evidence["singleton"] = {
            "defining_export_same": dictionary(defining).get(attribute) is module,
            "torch_export_same": dictionary(modules.get("torch")).get(attribute)
            is module,
        }
    elif name in EXTENSIONS:
        evidence["kind"] = "extension_submodule"
        parent = modules.get("torch._C")
        evidence["parent"] = describe(parent)
        evidence["parent_export_same"] = (
            dictionary(parent).get(name.rsplit(".", 1)[1]) is module
        )
    else:
        raise ValueError("Unknown dynamic object")
    if (
        fields.get("__name__") != name
        or "__spec__" not in fields
        or fields["__spec__"] is not None
    ):
        raise ValueError("Dynamic name/raw spec state differs")
    site = Path(site).resolve()

    def source(obj, expected_name, member):
        raw = describe(obj)
        entry = {"module": expected_name, "member": member, "raw": raw}
        evidence["bindings"].append(entry)
        path = ordinary_origin(obj, expected_name)
        if path != site / member:
            raise ValueError("Dynamic defining source differs")
        entry["binding"] = bind_file(path)
        if not entry["binding"]["valid"] or {
            owner["distribution"] for owner in entry["binding"]["owners"]
        } != {"torch"}:
            raise ValueError("Dynamic defining wheel owner differs")
        return path

    if name in BACKENDS:
        if type(retained) is not types.ModuleType or retained is module:
            raise ValueError("Retained original module missing/wrong")
        path = source(retained, name, member)
        evidence["class"] = class_source(type(module), name, class_name, retained, path)
        if name == "torch.backends.quantized":
            if type(module).__bases__ != (types.ModuleType,):
                raise ValueError("Quantized proxy base differs")
        else:
            parent = dictionary(modules.get("torch.backends")).get("m")
            path = source(parent, "torch.backends", "torch/backends/__init__.py")
            prop = dictionary(parent).get("PropModule")
            evidence["base_class"] = class_source(
                prop, "torch.backends", "PropModule", parent, path
            )
            if prop.__bases__ != (types.ModuleType,) or type(module).__bases__ != (
                prop,
            ):
                raise ValueError("PropModule relationship differs")
    elif name in DISPATCHERS:
        if (
            not all(evidence["singleton"].values())
            or inspect.getattr_static(module, "__file__", None) != pseudo
        ):
            raise ValueError("Dispatcher singleton/pseudo-file differs")
        path = source(defining, defining_name, "torch/" + pseudo)
        evidence["class"] = class_source(
            type(module), defining_name, class_name, defining, path
        )
        if type(module).__bases__ != (types.ModuleType,):
            raise ValueError("Dispatcher base differs")
    else:
        if type(module) is not types.ModuleType or not evidence["parent_export_same"]:
            raise ValueError("Extension parent/type relationship differs")
        path = ordinary_origin(parent, "torch._C")
        if (
            path.parent != site / "torch"
            or not path.name.startswith("_C.")
            or not path.name.endswith(".so")
        ):
            raise ValueError("Extension parent native path differs")
        if (
            not isinstance(fields.get("__file__"), str)
            or Path(fields["__file__"]).resolve() != path
        ):
            raise ValueError("Extension child file differs")
        source(parent, "torch._C", str(path.relative_to(site)))
        source(modules.get("torch"), "torch", "torch/__init__.py")
    return evidence

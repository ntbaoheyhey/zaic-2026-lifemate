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
LEGACY_NAMES = frozenset(BACKENDS) | frozenset(DISPATCHERS) | EXTENSIONS
NATIVE_PARENTS = {
    "torch._C._acc": "torch._C",
    "torch._C._aoti": "torch._C",
    "torch._C._cpu": "torch._C",
    "torch._C._cudart": "torch._C",
    "torch._C._cudnn": "torch._C",
    "torch._C._cusparselt": "torch._C",
    "torch._C._distributed": "torch._C",
    "torch._C._dynamo": "torch._C",
    "torch._C._dynamo.autograd_compiler": "torch._C._dynamo",
    "torch._C._dynamo.eval_frame": "torch._C._dynamo",
    "torch._C._dynamo.guards": "torch._C._dynamo",
    "torch._C._dynamo.utils": "torch._C._dynamo",
    "torch._C._export": "torch._C",
    "torch._C._export.pt2_archive_constants": "torch._C._export",
    "torch._C._fft": "torch._C",
    "torch._C._functionalization": "torch._C",
    "torch._C._functorch": "torch._C",
    "torch._C._instruction_counter": "torch._C",
    "torch._C._itt": "torch._C",
    "torch._C._jit": "torch._C",
    "torch._C._jit_tree_views": "torch._C",
    "torch._C._lazy": "torch._C",
    "torch._C._lazy_ts_backend": "torch._C",
    "torch._C._linalg": "torch._C",
    "torch._C._monitor": "torch._C",
    "torch._C._nativert": "torch._C",
    "torch._C._nested": "torch._C",
    "torch._C._nn": "torch._C",
    "torch._C._nvtx": "torch._C",
    "torch._C._onnx": "torch._C",
    "torch._C._profiler": "torch._C",
    "torch._C._return_types": "torch._C",
    "torch._C._sparse": "torch._C",
    "torch._C._special": "torch._C",
    "torch._C._te": "torch._C",
    "torch._C._verbose": "torch._C",
    "torch._C.cpp": "torch._C",
    "torch._C.cpp.nn": "torch._C.cpp",
}
NATIVE_EXPORTS = frozenset(NATIVE_PARENTS)
REQUIRED_EXPORT_KEYS = {
    "torch._C._dynamo.autograd_compiler": "compiled_autograd",
}
NATIVE_MEMBER = "torch/_C.cpython-313-x86_64-linux-gnu.so"
SOURCE_HASHES = {
    "torch/__init__.py": "0387d8b811b289287479c8bfdf4e1dac3a71b246f938d82da1331cf2dc8bf001",
    "torch/_VF.py": "5c87e1f29223cef1b4c9259c392733e04d3aec31684fef1391c9801b9a189fde",
}
NAMES = LEGACY_NAMES | NATIVE_EXPORTS | {"torch._VF"}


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
    if name in NATIVE_EXPORTS or name == "torch._VF":
        return bind_export(name, module, modules, site, bind_file, evidence)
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


def namespace_module(fields):
    """Represent only the ordinary origin fields retained in function globals."""
    module = types.ModuleType("observed_namespace")
    module.__dict__.clear()
    module.__dict__.update(
        (key, fields[key])
        for key in ("__name__", "__file__", "__spec__")
        if key in fields
    )
    return module


def export_source(module, name, member, site, bind_file, evidence):
    entry = {"module": name, "member": member, "raw": describe(module)}
    evidence["bindings"].append(entry)
    path = ordinary_origin(module, name)
    if path != Path(site).resolve() / member:
        raise ValueError("Export defining source differs")
    binding = bind_file(path)
    entry["binding"] = binding
    if not binding["valid"] or {
        owner["distribution"] for owner in binding["owners"]
    } != {"torch"}:
        raise ValueError("Export defining wheel owner differs")
    expected = SOURCE_HASHES.get(member)
    if expected is not None and any(
        owner["upstream"]["sha256"] != expected for owner in binding["owners"]
    ):
        raise ValueError("Export reviewed source digest differs")
    return path


def absent_file(module):
    missing = object()
    return (
        "__file__" not in dictionary(module)
        and inspect.getattr_static(module, "__file__", missing) is missing
    )


def bind_export(name, module, modules, site, bind_file, evidence):
    """Bind finite native exports or VF through observed static relationships."""
    root = modules.get("torch")
    core = modules.get("torch._C")
    fields = dictionary(module)
    evidence.update(
        kind="native_export" if name in NATIVE_EXPORTS else "vf_wrapper",
        raw=describe(module),
        bindings=[],
        root=describe(root),
        native_root=describe(core),
        root_export_same=dictionary(root).get("_C") is core and core is not None,
        file_absent=absent_file(module),
    )
    if name in NATIVE_EXPORTS:
        hops = []
        child_name = name
        while child_name != "torch._C":
            parent_name = NATIVE_PARENTS[child_name]
            parent = modules.get(parent_name)
            child = modules.get(child_name)
            matches = sorted(
                key
                for key, value in dictionary(parent).items()
                if type(key) is str and value is child and child is not None
            )
            hops.append(
                {
                    "parent_registry_name": parent_name,
                    "parent": describe(parent),
                    "name": child_name,
                    "registered": describe(child),
                    "matching_keys": matches,
                    "required_key": REQUIRED_EXPORT_KEYS.get(child_name),
                    "file_absent": absent_file(child),
                }
            )
            child_name = parent_name
        evidence["hops"] = list(reversed(hops))
        evidence["leaf_same"] = modules.get(name) is module
    else:
        cls = type(module)
        class_fields = dictionary(cls)
        methods = {}
        method_objects = {}
        for method_name in ("__init__", "__getattr__"):
            method = class_fields.get(method_name)
            method_objects[method_name] = method
            record = {"type": type_name(method)}
            methods[method_name] = record
            if type(method) is types.FunctionType:
                namespace = method.__globals__
                record.update(
                    module=method.__module__,
                    qualname=method.__qualname__,
                    filename=method.__code__.co_filename,
                    defining=describe(namespace_module(namespace)),
                    class_export_same=namespace.get("VFModule") is cls,
                    torch_export_same=namespace.get("torch") is root,
                )
        init = method_objects["__init__"]
        getter = method_objects["__getattr__"]
        same_globals = (
            type(init) is types.FunctionType
            and type(getter) is types.FunctionType
            and init.__globals__ is getter.__globals__
        )
        target = dictionary(core).get("_VariableFunctions")
        evidence.update(
            wrapper_export_same=dictionary(root).get("_VF") is module,
            registry_same=modules.get(name) is module,
            target_type=type_name(target),
            actual_target_type=type_name(fields.get("vf")),
            target_export_same=fields.get("vf") is target and target is not None,
            class_identity=type_name(module),
            bases=[
                {"module": base.__module__, "qualname": base.__qualname__}
                for base in cls.__bases__
            ],
            class_method_names=sorted(
                k for k, v in class_fields.items() if type(v) is types.FunctionType
            ),
            methods=methods,
            shared_method_globals=same_globals,
        )

    if (
        fields.get("__name__") != name
        or "__spec__" not in fields
        or fields["__spec__"] is not None
        or not evidence["file_absent"]
    ):
        raise ValueError("Export name/spec/file state differs")
    if (
        type(root) is not types.ModuleType
        or type(core) is not types.ModuleType
        or not evidence["root_export_same"]
    ):
        raise ValueError("Export root/native relationship differs")
    export_source(root, "torch", "torch/__init__.py", site, bind_file, evidence)
    export_source(core, "torch._C", NATIVE_MEMBER, site, bind_file, evidence)
    if name in NATIVE_EXPORTS:
        for hop in hops:
            raw = hop["registered"]
            if (
                not hop["matching_keys"]
                or (
                    hop["required_key"] is not None
                    and hop["required_key"] not in hop["matching_keys"]
                )
                or not hop["file_absent"]
                or raw["name"] != hop["name"]
                or raw["type"] != {"module": "builtins", "qualname": "module"}
                or not raw["spec_present"]
                or raw["spec"] is not None
            ):
                raise ValueError("Native export hop relationship differs")
        if type(module) is not types.ModuleType or not evidence["leaf_same"]:
            raise ValueError("Native export leaf identity differs")
    else:
        if (
            cls.__module__ != name
            or cls.__qualname__ != "VFModule"
            or cls.__bases__ != (types.ModuleType,)
            or not evidence["wrapper_export_same"]
            or not evidence["registry_same"]
            or not evidence["target_export_same"]
            or not same_globals
            or evidence["class_method_names"] != ["__getattr__", "__init__"]
        ):
            raise ValueError("VF class/export relationship differs")
        namespace = init.__globals__
        path = export_source(
            namespace_module(namespace), name, "torch/_VF.py", site, bind_file, evidence
        )
        for method_name, record in methods.items():
            if (
                record.get("module") != name
                or record.get("qualname") != "VFModule." + method_name
                or Path(record["filename"]).resolve() != path
                or not record["class_export_same"]
                or not record["torch_export_same"]
            ):
                raise ValueError("VF method/globals source differs")
    return evidence

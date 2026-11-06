"""Finite Triton native submodules derived from the reviewed source tree."""

import types
from pathlib import Path

import v13_dynamic_modules as dynamic

ROOT = "triton._C.libtriton"
NATIVE_MEMBER = "triton/_C/libtriton.so"
PARENTS = {
    "triton._C.libtriton.ir": ("triton._C.libtriton", "ir"),
    "triton._C.libtriton.passes": ("triton._C.libtriton", "passes"),
    "triton._C.libtriton.interpreter": ("triton._C.libtriton", "interpreter"),
    "triton._C.libtriton.llvm": ("triton._C.libtriton", "llvm"),
    "triton._C.libtriton.linear_layout": ("triton._C.libtriton", "linear_layout"),
    "triton._C.libtriton.gluon_ir": ("triton._C.libtriton", "gluon_ir"),
    "triton._C.libtriton.amd": ("triton._C.libtriton", "amd"),
    "triton._C.libtriton.nvidia": ("triton._C.libtriton", "nvidia"),
    "triton._C.libtriton.proton": ("triton._C.libtriton", "proton"),
    "triton._C.libtriton.passes.analysis": ("triton._C.libtriton.passes", "analysis"),
    "triton._C.libtriton.passes.common": ("triton._C.libtriton.passes", "common"),
    "triton._C.libtriton.passes.convert": ("triton._C.libtriton.passes", "convert"),
    "triton._C.libtriton.passes.ttir": ("triton._C.libtriton.passes", "ttir"),
    "triton._C.libtriton.passes.ttgpuir": ("triton._C.libtriton.passes", "ttgpuir"),
    "triton._C.libtriton.passes.llvmir": ("triton._C.libtriton.passes", "llvmir"),
    "triton._C.libtriton.passes.gluon": ("triton._C.libtriton.passes", "gluon"),
    "triton._C.libtriton.amd.passes": ("triton._C.libtriton.amd", "passes"),
    "triton._C.libtriton.amd.hipblas": ("triton._C.libtriton.amd", "hipblas"),
    "triton._C.libtriton.amd.passes.ttgpuir": (
        "triton._C.libtriton.amd.passes",
        "ttgpuir",
    ),
    "triton._C.libtriton.nvidia.passes": ("triton._C.libtriton.nvidia", "passes"),
    "triton._C.libtriton.nvidia.cublas": ("triton._C.libtriton.nvidia", "cublas"),
    "triton._C.libtriton.nvidia.passes.nvws": (
        "triton._C.libtriton.nvidia.passes",
        "nvws",
    ),
    "triton._C.libtriton.nvidia.passes.ttgpuir": (
        "triton._C.libtriton.nvidia.passes",
        "ttgpuir",
    ),
    "triton._C.libtriton.nvidia.passes.ttnvgpuir": (
        "triton._C.libtriton.nvidia.passes",
        "ttnvgpuir",
    ),
    "triton._C.libtriton.nvidia.passes.hopper": (
        "triton._C.libtriton.nvidia.passes",
        "hopper",
    ),
}
NAMES = frozenset(PARENTS)
TREE_NAMES = NAMES | {ROOT}


def bind(name, module, modules, site, bind_file, evidence):
    """Bind existing child objects through exact source-defined native exports."""
    root = modules.get(ROOT)
    evidence.update(
        kind="triton_native_submodule",
        raw=dynamic.describe(module),
        native_root=dynamic.describe(root),
        leaf_same=modules.get(name) is module,
        bindings=[],
        hops=[],
    )
    child_name = name
    while child_name != ROOT:
        parent_name, required_key = PARENTS[child_name]
        parent = modules.get(parent_name)
        child = modules.get(child_name)
        keys = sorted(
            key
            for key, value in dynamic.dictionary(parent).items()
            if type(key) is str and child is not None and value is child
        )
        evidence["hops"].append(
            {
                "parent_registry_name": parent_name,
                "parent": dynamic.describe(parent),
                "name": child_name,
                "registered": dynamic.describe(child),
                "required_key": required_key,
                "matching_keys": keys,
                "parent_export_same": dynamic.dictionary(parent).get(required_key)
                is child,
            }
        )
        child_name = parent_name
    evidence["hops"].reverse()

    source = {"module": ROOT, "member": NATIVE_MEMBER, "raw": dynamic.describe(root)}
    evidence["bindings"].append(source)
    path = dynamic.ordinary_origin(root, ROOT)
    if path != Path(site).resolve() / NATIVE_MEMBER:
        raise ValueError("Triton native root path differs")
    binding = bind_file(path)
    source["binding"] = binding
    if not binding["valid"] or {
        owner["distribution"] for owner in binding["owners"]
    } != {"triton"}:
        raise ValueError("Triton native root wheel binding differs")
    if type(root) is not types.ModuleType or not evidence["leaf_same"]:
        raise ValueError("Triton native root or leaf registry identity differs")

    native_file = dynamic.dictionary(root)["__file__"]
    for hop in evidence["hops"]:
        raw = hop["registered"]
        if (
            hop["required_key"] not in hop["matching_keys"]
            or not hop["parent_export_same"]
            or raw["name"] != hop["name"]
            or type(modules.get(hop["name"])) is not types.ModuleType
            or not raw["file_present"]
            or raw["file"] != native_file
            or raw["static_file"] != native_file
            or not raw["spec_present"]
            or raw["spec"] is not None
        ):
            raise ValueError("Triton native submodule shape or parent export differs")
    return evidence

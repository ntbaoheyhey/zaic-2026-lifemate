"""Finite native launcher census and original lazy-kernel ownership validation."""

from __future__ import annotations

import types
from pathlib import Path

import v13_cuda_construction as construction
import v13_cuda_receipts as receipts
import v13_dynamic_modules as dynamic
import v13_generated_cuda as utility
import v13_launcher_construction as launcher
import v13_provenance_probe as provenance

SOURCES = (*utility.SOURCES, launcher.COMPILER_MEMBER, "triton/runtime/jit.py")


def bind_class(witness, instance, module_name, class_name, event, evidence):
    defining = witness.modules.get(module_name)
    path = witness.site / (module_name.replace(".", "/") + ".py")
    evidence["class"] = dynamic.class_source(
        type(instance), module_name, class_name, defining, path
    )
    function = construction.source_function(
        dynamic.dictionary(defining), event["function"]
    )
    if (
        id(function.__code__) != event["code_id"]
        or function.__globals__ is not dynamic.dictionary(defining)
        or id(function) != event["callable_id"]
    ):
        raise ValueError("Live launcher callable differs from observed construction")


def bind_wrapper(witness, module, instance, parent, events, evidence):
    returned = receipts.only_return(events, "wrap_handle_tensordesc")
    called = witness.events[returned["call_index"]]
    launcher.verify_callable(witness, called)
    live = witness.live[called["index"]]["locals"]
    source = parent["launcher"]["source"]
    captured = called["launcher"]
    if (
        captured["signature"] != source["signature"]
        or captured["tensordesc_meta"] != source["tensordesc_meta"]
        or launcher.typed_value(live["signature"]) != captured["signature"]
        or launcher.typed_value(live["tensordesc_meta"]) != captured["tensordesc_meta"]
    ):
        raise ValueError("Descriptor wrapper arguments differ from generated source")
    native = dynamic.dictionary(module).get("launch")
    result = witness.live[returned["index"]]["result"]
    actual = dynamic.dictionary(instance).get("launch")
    evidence.update(
        native_type=dynamic.type_name(native),
        observed_result_same=result is actual,
        observed_input_same=live.get("launcher") is native,
        actual_type=dynamic.type_name(actual),
    )
    if (
        type(native) is not types.BuiltinFunctionType
        or native.__name__ != "launch"
        or native.__module__ != launcher.NAME
        or native.__self__ is not module
        or result is not actual
        or live.get("launcher") is not native
    ):
        raise ValueError("Launcher native export or observed wrapper identity differs")
    signature = live["signature"]
    indices = {
        index
        for index, value in enumerate(signature.values())
        if type(value) is str and value.startswith("tensordesc")
    }
    evidence["descriptor_indices"] = sorted(indices)
    if not indices:
        if actual is not native:
            raise ValueError("Ordinary launcher differs from direct native export")
        return
    namespace = dynamic.dictionary(witness.modules.get(launcher.BACKEND))
    wrapper = construction.source_function(namespace, "wrap_handle_tensordesc")
    codes = [
        value
        for value in wrapper.__code__.co_consts
        if type(value) is types.CodeType and value.co_name == "inner"
    ]
    if (
        type(actual) is not types.FunctionType
        or len(codes) != 1
        or actual.__code__ is not codes[0]
        or actual.__globals__ is not namespace
    ):
        raise ValueError("Descriptor wrapper source code or globals differ")
    closure = dict(
        zip(
            actual.__code__.co_freevars,
            [cell.cell_contents for cell in actual.__closure__],
            strict=True,
        )
    )
    metadata = live["tensordesc_meta"] or [None] * len(indices)
    evidence["closure"] = {
        "names": sorted(closure),
        "native_same": closure.get("launcher") is native,
        "indices": sorted(closure.get("tensordesc_indices", ())),
        "metadata": launcher.typed_value(closure.get("tensordesc_meta")),
    }
    if (
        set(closure) != {"launcher", "tensordesc_indices", "tensordesc_meta"}
        or closure["launcher"] is not native
        or type(closure["tensordesc_indices"]) is not set
        or closure["tensordesc_indices"] != indices
        or launcher.typed_value(closure["tensordesc_meta"])
        != launcher.typed_value(metadata)
    ):
        raise ValueError("Descriptor wrapper closure differs from construction")


def bind_kernel(witness, parent, instance, evidence):
    ancestor_index = parent.get("parent_call")
    evidence["enclosing_call"] = ancestor_index
    if ancestor_index is None:
        evidence["scope"] = "direct source-defined launcher construction"
        return
    ancestor = witness.events[ancestor_index]
    if (
        ancestor["function"] != "CompiledKernel._init_handles"
        or not ancestor["accepted"]
    ):
        raise ValueError("Launcher enclosing selected construction is unsupported")
    events = receipts.children(witness.events, ancestor)
    returned = receipts.only_return(events, "CompiledKernel._init_handles")
    kernel = witness.live[ancestor_index]["locals"]["self"]
    fields = dynamic.dictionary(kernel)
    original = witness.live[parent["index"]]["locals"]
    evidence.update(
        scope="observed lazy kernel handles",
        kernel_type=dynamic.type_name(kernel),
        return_index=returned["index"],
        run_same=fields.get("_run") is instance,
        source_same=fields.get("src") is original.get("src"),
        metadata_same=fields.get("metadata") is original.get("metadata"),
        native_handles_present=fields.get("module") is not None
        and fields.get("function") is not None,
    )
    bind_class(witness, kernel, launcher.COMPILER, "CompiledKernel", ancestor, evidence)
    if not all(
        evidence[name]
        for name in (
            "run_same",
            "source_same",
            "metadata_same",
            "native_handles_present",
        )
    ):
        raise ValueError("Lazy kernel handles or launcher ownership are incomplete")


def bind_instance(witness, module, record, loaded, evidence):
    call = witness.events[record["call_index"]]
    parent, events = launcher.constructor_events(witness, call)
    returned = receipts.only_return(events, "CudaLauncher.__init__")
    instance = witness.live[parent["index"]]["locals"]["self"]
    final = witness.live[returned["index"]]["locals"]
    evidence.update(
        constructor_index=parent["index"],
        return_index=returned["index"],
        instance_id=id(instance),
        module_id=id(module),
        module=dynamic.describe(module),
        native={},
        wrapper={},
        kernel={},
    )
    utility.verify_module(module, evidence["native"], loaded, name=launcher.NAME)
    bind_class(witness, instance, launcher.BACKEND, "CudaLauncher", parent, evidence)
    if final.get("self") is not instance or final.get("mod") is not module:
        raise ValueError(
            "Launcher initializer returned a different instance or extension"
        )
    backend = dynamic.dictionary(witness.modules.get(launcher.BACKEND))
    config = dynamic.dictionary(witness.modules.get(utility.DRIVER)).get("driver")
    active = dynamic.dictionary(config).get("_active")
    if dynamic.dictionary(active).get("launcher_cls") is not backend.get(
        "CudaLauncher"
    ):
        raise ValueError("Active driver launcher class differs")
    bind_wrapper(witness, module, instance, parent, events, evidence["wrapper"])
    bind_kernel(witness, parent, instance, evidence["kernel"])


def verify_registry(witness, cache_root, loaded, evidence):
    root = Path(cache_root).resolve()
    names = {utility.NAME, launcher.NAME}
    for name, module in list(witness.modules.items()):
        fields = dynamic.dictionary(module)
        path = fields.get("__file__")
        generated = type(path) is str and Path(path).resolve().is_relative_to(root)
        if name not in names and not generated:
            continue
        row = {"name": name, "raw": dynamic.describe(module), "observed_return": False}
        evidence.append(row)
        row["observed_return"] = any(
            value is module and item["request"]["name"] == name
            for value, item in loaded
        )
        if name not in names or not row["observed_return"]:
            raise ValueError(
                "Generated extension registry contains an uncaptured object"
            )
    evidence.append(
        {"name": launcher.NAME, "present": launcher.NAME in witness.modules}
    )


def observe(witness, cache_root, maps, bind_file, *, prior_creations=()):
    """Validate every captured native extension while retaining each independent failure."""
    report = {
        "accepted": False,
        "sources": [],
        "utility": {},
        "utility_module": {},
        "launchers": [],
        "registry": [],
        "mappings": {},
        "errors": [],
    }
    report["construction"], loaded = receipts.collect(
        witness,
        cache_root,
        prior_creations=prior_creations,
        source_validator=launcher.launcher_source,
    )
    utility_loaded = [
        (value, item)
        for value, item in loaded
        if item["request"]["name"] == utility.NAME
    ]
    utility_module = witness.modules.get(utility.NAME)
    rows = utility.mapped_files(maps, cache_root)
    report["mappings"]["rows"] = rows
    checks = (
        lambda: utility.verify_sources(
            witness, bind_file, report["sources"], members=SOURCES
        ),
        lambda: utility.verify_driver(
            witness, utility_module, utility_loaded, report["utility"]
        ),
        lambda: utility.verify_module(
            utility_module, report["utility_module"], utility_loaded
        ),
        lambda: utility.verify_mappings(rows, loaded, report["mappings"]),
        lambda: verify_registry(witness, cache_root, loaded, report["registry"]),
    )
    for check in checks:
        try:
            check()
        except Exception as error:  # noqa: BLE001 - preserve all available boundary evidence
            report["errors"].append(provenance.error(error))
    for module, record in loaded:
        if record["request"]["name"] != launcher.NAME:
            continue
        evidence = {"accepted": False, "construction_index": record["call_index"]}
        report["launchers"].append(evidence)
        try:
            bind_instance(witness, module, record, loaded, evidence)
            evidence["accepted"] = True
        except Exception as error:  # noqa: BLE001 - earlier and later launchers remain visible
            evidence["error"] = provenance.error(error)
            report["errors"].append(evidence["error"])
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

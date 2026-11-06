"""Finite configured-object observations for the T044 full-model comparison."""

from __future__ import annotations

import functools
import inspect
import os
import sys
import types
from pathlib import Path

import v13_provenance_probe as p

QWEN = "transformers.models.qwen3_5.modeling_qwen3_5"
CHUNK = "fla.ops.gated_delta_rule.chunk"
RECURRENT = "fla.ops.gated_delta_rule.fused_recurrent"
NORM = "fla.modules.norm.fused_norm_gate"
ATTENTION_KEY = "lifemate_p2_training_efficient_sdpa"


def exported(modules, module, qualified):
    value = modules[module]
    for name in qualified.split("."):
        value = inspect.getattr_static(value, name)
    return value


def raw_chain(value):
    """Retain bounded actual wrapper evidence before accepting its shape."""
    rows, objects, seen = [], [], set()
    while value is not None and len(rows) < 8:
        row = {
            "type": type(value).__module__ + "." + type(value).__qualname__,
            "module": getattr(value, "__module__", None),
            "qualname": getattr(value, "__qualname__", None),
        }
        rows.append(row)
        objects.append(value)
        if id(value) in seen:
            row["cycle"] = True
            break
        seen.add(id(value))
        if isinstance(value, types.FunctionType):
            row.update(
                code_file=value.__code__.co_filename,
                code_qualname=value.__code__.co_qualname,
                code_first_line=value.__code__.co_firstlineno,
                globals_module=value.__globals__.get("__name__"),
            )
        value = getattr(value, "__wrapped__", None)
    if value is not None and len(rows) == 8:
        rows[-1]["truncated"] = True
    return rows, objects


def source_binding(path, owner, runtime, local_sources):
    path = str(Path(path).resolve())
    if owner == "inner":
        matches = [
            row
            for row in local_sources.values()
            if str(Path(row["path"]).resolve()) == path
        ]
        if (
            len(matches) != 1
            or p.fingerprint(path).get("sha256") != matches[0]["sha256"]
        ):
            raise ValueError("Inner callable source differs")
        return {"path": path, "owner": owner, "sha256": matches[0]["sha256"]}
    matches = [
        row
        for row in runtime["modules"]
        if row.get("path") and str(Path(row["path"]).resolve()) == path
    ]
    if not matches or any(not row.get("accepted") for row in matches):
        raise ValueError("Callable source lacks an accepted active module binding")
    bindings = [row.get("binding", {}) for row in matches]
    if any(
        not binding.get("valid")
        or {row["distribution"] for row in binding.get("owners", [])} != {owner}
        for binding in bindings
    ):
        raise ValueError("Callable source owner differs")
    return {"path": path, "owner": owner, "binding": bindings[0]}


def bind_object(value, declaration, chain, modules, runtime, local_sources, row):
    raw, objects = raw_chain(value)
    row["raw_chain"] = raw
    module_name, qualified, owner = declaration
    if (
        not raw
        or raw[0]["module"] != module_name
        or raw[0]["qualname"] != qualified
        or exported(modules, module_name, qualified) is not value
        or any(item.get("cycle") or item.get("truncated") for item in raw)
    ):
        raise ValueError("Actual selector export identity differs")
    module = modules[module_name]
    row["declaration"] = source_binding(module.__file__, owner, runtime, local_sources)
    if chain is None:
        if not isinstance(value, type) or len(objects) != 1:
            raise ValueError("Expected an actual exported class")
        return
    if len(raw) != len(chain):
        raise ValueError("Actual wrapper-chain length differs")
    row["code_bindings"] = []
    for actual, function, expected in zip(raw, objects, chain, strict=True):
        code_module, code_qualified, code_owner = expected
        defining = modules[code_module]
        if (
            not isinstance(function, types.FunctionType)
            or actual["code_qualname"] != code_qualified
            or function.__globals__ is not vars(defining)
            or Path(actual["code_file"]).resolve() != Path(defining.__file__).resolve()
        ):
            raise ValueError("Actual wrapper code or defining globals differ")
        row["code_bindings"].append(
            source_binding(actual["code_file"], code_owner, runtime, local_sources)
        )
    if declaration == (CHUNK, "chunk_gated_delta_rule", "fla-core"):
        bind_chunk_closures(objects, modules, row)


def bind_chunk_closures(objects, modules, row):
    """Bind the source-defined wrapped targets and dispatch registry by identity."""
    evidence = []
    row["closure_bindings"] = evidence
    for index, function in enumerate(objects[:-1]):
        cells = dict(
            zip(function.__code__.co_freevars, function.__closure__ or (), strict=True)
        )
        values = {name: cell.cell_contents for name, cell in cells.items()}
        item = {"freevars": list(cells), "accepted": False}
        evidence.append(item)
        target_name = "fn" if index == 0 else "default_function"
        target, context = values.get(target_name), values.get("self")
        item.update(
            target_is_wrapped=target is objects[index + 1],
            context_class=type(context).__module__ + "." + type(context).__qualname__,
        )
        if target is not objects[index + 1]:
            raise ValueError(
                "FLA wrapper closure target differs from its wrapped object"
            )
        if index == 0:
            item.update(
                callback_is_none=getattr(context, "callback", object()) is None,
                wrapping=getattr(context, "wrapping", None),
                message_is_none=getattr(context, "msg", object()) is None,
                original_callable_matches=getattr(
                    function, "_torchdynamo_orig_callable", None
                )
                is target,
                wrapper_identity_matches=getattr(
                    function, "_torchdynamo_wrapper_id", None
                )
                == id(function),
                disabled=getattr(function, "_torchdynamo_disable", None),
                recursive=getattr(function, "_torchdynamo_disable_recursive", None),
            )
            if type(context) is not modules[
                "torch._dynamo.eval_frame"
            ].DisableContext or not all(
                item[key] is True
                for key in (
                    "callback_is_none",
                    "wrapping",
                    "message_is_none",
                    "original_callable_matches",
                    "wrapper_identity_matches",
                    "disabled",
                    "recursive",
                )
            ):
                raise ValueError("Torch disable closure context differs")
        else:
            registry = modules["fla.backends"]
            item["registered_context_matches"] = (
                vars(registry)["_operation_registries"].get("gated_delta_rule")
                is context
            )
            item["operation_name"] = getattr(context, "operation_name", None)
            if (
                type(context) is not registry.BackendRegistry
                or not item["registered_context_matches"]
                or item["operation_name"] != "gated_delta_rule"
            ):
                raise ValueError("FLA dispatch registry closure differs")
        item["accepted"] = True


def declarations():
    """Source-backed exported classes and fixed simple functions."""
    return {
        "tokenizer": (
            "transformers.models.qwen2.tokenization_qwen2",
            "Qwen2Tokenizer",
            "transformers",
        ),
        "peft": ("peft.peft_model", "PeftModelForCausalLM", "peft"),
        "tuner": ("peft.tuners.lora.model", "LoraModel", "peft"),
        "model": (QWEN, "Qwen3_5ForConditionalGeneration", "transformers"),
        "adapter": ("peft.tuners.lora.bnb", "Linear4bit", "peft"),
        "quantized": ("bitsandbytes.nn.modules", "Linear4bit", "bitsandbytes"),
        "block": (QWEN, "Qwen3_5GatedDeltaNet", "transformers"),
        "convolution": ("torch.nn.modules.conv", "Conv1d", "torch"),
        "norm": (NORM, "FusedRMSNormGated", "fla-core"),
        "adamw": ("torch.optim.adamw", "AdamW", "torch"),
        "scaler": ("torch.amp.grad_scaler", "GradScaler", "torch"),
        "autocast": ("torch.amp.autocast_mode", "autocast", "torch"),
        "native_wrapper": (
            "bitsandbytes.cextension",
            "CudaBNBNativeLibrary",
            "bitsandbytes",
        ),
        "recurrent": (RECURRENT, "fused_recurrent_gated_delta_rule", "fla-core"),
        "conv_update": (QWEN, "torch_causal_conv1d_update", "transformers"),
        "attention": ("p2_training_runtime", "efficient_attention", "inner"),
        "mask": ("transformers.masking_utils", "sdpa_mask", "transformers"),
    }


def observe(model, tokenizer, config, runtime, local_sources, output, *, modules=None):
    """Inspect configured selectors without imports, tensor work or RNG draws."""
    modules = dict(sys.modules) if modules is None else modules
    report = {
        "accepted": False,
        "selectors": [],
        "errors": [],
        "configuration_only": True,
    }
    expected = declarations()

    def add(name, get_value, declaration, chain=None):
        row = {"name": name, "accepted": False}
        report["selectors"].append(row)
        try:
            value = get_value()
            bind_object(value, declaration, chain, modules, runtime, local_sources, row)
            row["accepted"] = True
        except Exception as exc:  # noqa: BLE001 - preserve every configured selector
            row["error"] = p.error(exc)
        return row

    def simple(name, get_value, key):
        declaration = expected[key]
        return add(name, get_value, declaration, [declaration])

    try:
        add("tokenizer.class", lambda: type(tokenizer), expected["tokenizer"])
        add("model.peft_class", lambda: type(model), expected["peft"])
        add("model.tuner_class", lambda: type(model.base_model), expected["tuner"])
        add(
            "model.foundation_class",
            lambda: type(model.base_model.model),
            expected["model"],
        )
        base = model.base_model.model
        named = dict(base.named_modules())
        paths = config["selected_modules"]
        if len(paths) != 124 or len(set(paths)) != 124:
            raise ValueError("Original 124 selected adapter paths required")
        for path in paths:
            add(
                path + ".adapter_class",
                lambda path=path: type(named[path]),
                expected["adapter"],
            )
            add(
                path + ".base_class",
                lambda path=path: type(named[path].base_layer),
                expected["quantized"],
            )

        fla = modules["fla.backends"]
        dispatch_disabled = vars(fla)["_DISPATCH_DISABLED"]
        if type(dispatch_disabled) is not bool:
            raise ValueError("FLA dispatch policy has an unknown representation")
        chunk_chain = [
            (
                "torch._dynamo.eval_frame",
                "DisableContext.__call__.<locals>._fn",
                "torch",
            )
        ]
        if not dispatch_disabled:
            chunk_chain.append(
                (
                    "fla.backends",
                    "BackendRegistry.dispatch.<locals>.wrapper",
                    "fla-core",
                )
            )
        chunk_declaration = (CHUNK, "chunk_gated_delta_rule", "fla-core")
        chunk_chain.append(chunk_declaration)
        report["fla_dispatch_disabled"] = dispatch_disabled
        report["FLA_DISABLE_BACKEND_DISPATCH"] = os.environ.get(
            "FLA_DISABLE_BACKEND_DISPATCH"
        )
        if dispatch_disabled != (report["FLA_DISABLE_BACKEND_DISPATCH"] == "1"):
            raise ValueError("FLA dispatch environment and imported policy differ")
        add(
            "qwen.chunk",
            lambda: vars(modules[QWEN])["chunk_gated_delta_rule"],
            chunk_declaration,
            chunk_chain,
        )
        simple(
            "qwen.recurrent",
            lambda: vars(modules[QWEN])["fused_recurrent_gated_delta_rule"],
            "recurrent",
        )
        layer_types = list(base.config.text_config.layer_types)
        if len(layer_types) != 32 or layer_types != [
            "full_attention" if index % 4 == 3 else "linear_attention"
            for index in range(32)
        ]:
            raise ValueError("Pinned Qwen layer-type table differs")
        linear_paths = [
            f"model.language_model.layers.{index}.linear_attn"
            for index in range(32)
            if layer_types[index] == "linear_attention"
        ]
        report["linear_block_paths"] = linear_paths
        for path in linear_paths:
            add(path + ".class", lambda path=path: type(named[path]), expected["block"])
            add(
                path + ".conv1d",
                lambda path=path: type(named[path].conv1d),
                expected["convolution"],
            )
            add(
                path + ".norm",
                lambda path=path: type(named[path].norm),
                expected["norm"],
            )
            add(
                path + ".chunk",
                lambda path=path: named[path].chunk_gated_delta_rule,
                chunk_declaration,
                chunk_chain,
            )
            simple(
                path + ".recurrent",
                lambda path=path: named[path].recurrent_gated_delta_rule,
                "recurrent",
            )
            simple(
                path + ".conv_update",
                lambda path=path: named[path].causal_conv1d_update,
                "conv_update",
            )
            row = {"name": path + ".causal_conv1d_fn", "accepted": False}
            report["selectors"].append(row)
            try:
                value = named[path].causal_conv1d_fn
                row["value"] = None if value is None else raw_chain(value)[0]
                if value is not None:
                    raise ValueError(
                        "Optional causal convolution differs from the accepted closure"
                    )
                row["accepted"] = True
            except Exception as exc:  # noqa: BLE001
                row["error"] = p.error(exc)

        attention = modules["transformers.modeling_utils"].ALL_ATTENTION_FUNCTIONS
        masks = modules["transformers.masking_utils"].ALL_MASK_ATTENTION_FUNCTIONS
        simple("registered.attention", lambda: attention[ATTENTION_KEY], "attention")
        simple("registered.mask", lambda: masks[ATTENTION_KEY], "mask")
        if masks[ATTENTION_KEY] is not masks["sdpa"]:
            raise ValueError("Training mask registry differs from the SDPA mask")
        torch = modules["torch"]
        add("optimizer.class", lambda: torch.optim.AdamW, expected["adamw"])
        add(
            "optimizer.original_step",
            lambda: torch.optim.AdamW.step,
            ("torch.optim.adam", "Adam.step", "torch"),
            [
                (
                    "torch.optim.optimizer",
                    "_use_grad_for_differentiable.<locals>._use_grad",
                    "torch",
                ),
                ("torch.optim.adam", "Adam.step", "torch"),
            ],
        )
        add("amp.scaler", lambda: torch.amp.GradScaler, expected["scaler"])
        add("amp.autocast", lambda: torch.autocast, expected["autocast"])
        checkpoint = modules["torch.utils.checkpoint"].checkpoint
        checkpoint_declaration = ("torch.utils.checkpoint", "checkpoint", "torch")
        checkpoint_chain = [
            ("torch._compile", "_disable_dynamo.<locals>.inner", "torch"),
            checkpoint_declaration,
        ]
        add(
            "checkpoint.function",
            lambda: checkpoint,
            checkpoint_declaration,
            checkpoint_chain,
        )
        checkpoint_paths = []
        for path, module in named.items():
            if not hasattr(module, "_gradient_checkpointing_func"):
                continue
            checkpoint_paths.append(path)
            row = {"name": path + ".checkpoint_partial", "accepted": False}
            report["selectors"].append(row)
            try:
                value = module._gradient_checkpointing_func
                row["type"] = type(value).__module__ + "." + type(value).__qualname__
                if not isinstance(value, functools.partial):
                    raise TypeError("Unknown checkpoint partial representation")
                row["argument_types"] = [
                    type(item).__module__ + "." + type(item).__qualname__
                    for item in value.args
                ]
                row["keywords"] = {
                    str(key): item
                    if type(item) in (str, int, bool, type(None))
                    else repr(item)[:200]
                    for key, item in value.keywords.items()
                }
                row["function_identity"] = value.func is checkpoint
                if (
                    value.func is not checkpoint
                    or value.args
                    or value.keywords != {"use_reentrant": False}
                ):
                    raise ValueError("Actual checkpoint function or options differ")
                row["accepted"] = True
            except Exception as exc:  # noqa: BLE001
                row["error"] = p.error(exc)
        required_checkpoints = {
            f"model.language_model.layers.{index}" for index in range(32)
        }
        if not required_checkpoints <= set(checkpoint_paths):
            raise ValueError("Required text-block checkpoint selectors missing")
        report["checkpoint_paths"] = checkpoint_paths

        native = modules["bitsandbytes.cextension"].lib
        add(
            "bitsandbytes.native_wrapper",
            lambda: type(native),
            expected["native_wrapper"],
        )
        native_row = {"name": "bitsandbytes.native_mapping", "accepted": False}
        report["selectors"].append(native_row)
        try:
            path = str(Path(native._lib._name).resolve())
            native_row.update(path=path, compiled_with_cuda=native.compiled_with_cuda)
            matches = [
                row for row in runtime["mappings"] if row.get("resolved_path") == path
            ]
            native_row["mappings"] = matches
            if (
                native.compiled_with_cuda is not True
                or not matches
                or any(
                    not row.get("accepted")
                    or not row.get("binding", {}).get("valid")
                    or {owner["distribution"] for owner in row["binding"]["owners"]}
                    != {"bitsandbytes"}
                    for row in matches
                )
            ):
                raise ValueError(
                    "Actual bitsandbytes native handle lacks accepted mapping"
                )
            native_row["accepted"] = True
        except Exception as exc:  # noqa: BLE001
            native_row["error"] = p.error(exc)
        for name, qualified in (
            ("multi_epoch_cuda", "_publish"),
            ("multi_epoch_cuda", "_restore"),
            ("v13_continuation_diagnostic", "run_diagnostic"),
            ("v13_cuda_readiness", "load_foundation"),
        ):
            declaration = (name, qualified, "inner")
            add(
                "inner." + qualified,
                lambda name=name, qualified=qualified: exported(
                    modules, name, qualified
                ),
                declaration,
                [declaration],
            )
    except Exception as exc:  # noqa: BLE001 - earlier selectors survive a missing model branch
        report["errors"].append(p.error(exc))
    finally:
        report["accepted"] = bool(
            report["selectors"]
            and not report["errors"]
            and all(row["accepted"] for row in report["selectors"])
        )
        p.atomic(output, report)
    return report

"""CPU-only Qwen3.5 LoRA module/budget planning from local tensor headers.

This does not instantiate a model or allocate Metal tensors. Static compatibility
is not a training smoke, an adapter parameter audit, or a G3/G4 pass.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import re
from collections import Counter
from pathlib import Path

from count_model_tensors import audit, read_headers
from transcribe_training import digest

from lifemate.data import declared_budget
from lifemate.run_io import atomic_json

ATTENTION = {"self_attn." + key for key in ("q_proj", "k_proj", "v_proj", "o_proj")}
LINEAR_ATTENTION = {
    "linear_attn." + key
    for key in ("in_proj_qkv", "in_proj_z", "in_proj_b", "in_proj_a", "out_proj")
}
MLP = {"mlp." + key for key in ("gate_proj", "up_proj", "down_proj")}


def plan_modules(config, tensors, *, num_layers=None, rank=16, alpha=32):
    if config.get("model_type") != "qwen3_5":
        raise ValueError("Only the inspected qwen3_5 architecture is supported")
    text = config["text_config"]
    total_layers = text["num_hidden_layers"]
    num_layers = total_layers // 2 if num_layers is None else num_layers
    if type(num_layers) is not int or not 0 < num_layers <= total_layers:
        raise ValueError("Select a positive number of final layers")
    if type(rank) is not int or rank < 1 or not math.isfinite(alpha) or alpha <= 0:
        raise ValueError("Positive rank and finite positive alpha required")
    interval = text["full_attention_interval"]
    if type(interval) is not int or interval < 1:
        raise ValueError("Invalid full-attention interval")
    quant = config.get("quantization", {})
    selected, seen = [], {}
    for name, spec in sorted(tensors.items()):
        match = re.fullmatch(
            r"language_model\.model\.layers\.(\d+)\.(.+)\.weight", name
        )
        if not match:
            continue
        layer, key = int(match[1]), match[2]
        if not total_layers - num_layers <= layer < total_layers:
            continue
        if key not in ATTENTION | LINEAR_ATTENTION | MLP:
            continue
        shape = spec["shape"]
        if len(shape) != 2 or any(type(d) is not int or d <= 0 for d in shape):
            raise ValueError("LoRA projections must have nonempty matrix weights")
        output_dims, input_dims = shape
        if spec["dtype"] == "U32":
            if quant.get("bits") not in (2, 4, 8) or quant.get("mode") != "affine":
                raise ValueError("Unsupported quantized projection")
            input_dims *= 32 // quant["bits"]
            scales = tensors.get(name.removesuffix(".weight") + ".scales", {})
            expected = [output_dims, input_dims // quant["group_size"]]
            if scales.get("shape") != expected or input_dims % quant["group_size"]:
                raise ValueError("Packed projection and scale dimensions disagree")
        elif spec["dtype"] not in ("BF16", "F16", "F32"):
            raise ValueError("Unsupported projection dtype")
        seen.setdefault(layer, set()).add(key)
        selected.append(
            {
                "module": name.removesuffix(".weight"),
                "layer": layer,
                "key": key,
                "logical_shape": [output_dims, input_dims],
                "lora_a_shape": [input_dims, rank],
                "lora_b_shape": [rank, output_dims],
                "planned_parameters": rank * (input_dims + output_dims),
            }
        )
    for layer in range(total_layers - num_layers, total_layers):
        attention = ATTENTION if (layer + 1) % interval == 0 else LINEAR_ATTENTION
        if seen.get(layer) != attention | MLP:
            raise ValueError("Missing or unexpected projection for selected layer")
    return {
        "fine_tune_type": "lora",
        "num_layers": num_layers,
        "lora_parameters": {
            "rank": rank,
            "scale": alpha / rank,
            "dropout": 0.05,
            "keys": sorted({m["key"] for m in selected}),
        },
        "alpha": alpha,
        "scale_semantics": "MLX LoRALinear multiplies the update directly by scale; PEFT alpha/rank=32/16=2, not scale=32.",
        "module_count": len(selected),
        "modules_by_key": dict(Counter(m["key"] for m in selected)),
        "planned_adapter_parameters": sum(m["planned_parameters"] for m in selected),
        "modules": selected,
        "excluded": ["embedding", "output head", "norm", "conv1d", "vision"],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--asr", required=True, type=Path)
    p.add_argument("--num-layers", type=int)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    if args.output.exists():
        p.error("Output exists; select a fresh filename")
    allowlist = json.loads(Path("configs/models.json").read_text())
    for path, entry in ((args.model, "qwen3.5-4b"), (args.asr, "qwen3-asr")):
        manifest = json.loads((path / "download-manifest.json").read_text())
        if any(manifest.get(k) != allowlist[entry][k] for k in ("repo_id", "revision")):
            raise ValueError("Local model is outside pinned allowlist")
    config = json.loads((args.model / "config.json").read_text())
    tensors, files = read_headers(args.model)
    plan = plan_modules(config, tensors, num_layers=args.num_layers)
    adapter_count = plan["planned_adapter_parameters"]
    declared = declared_budget(str(args.model), str(args.asr))
    declared_llm = declared["llm"]["base_parameter_count"] + adapter_count
    declared_total = declared["declared_parameters"] + adapter_count
    if declared_llm >= 5_000_000_000 or declared_total >= 6_000_000_000:
        raise ValueError("Planned adapters exceed declared parameter budget")
    llm, asr = audit(args.model), audit(args.asr)
    llm_count = llm["conservative_elements_including_auxiliary"] + adapter_count
    total = llm_count + asr["conservative_elements_including_auxiliary"]
    if llm_count >= 5_000_000_000 or total >= 6_000_000_000:
        raise ValueError("Planned adapters exceed conservative parameter budget")
    installed = importlib.metadata.distribution("mlx-lm")
    source = Path(installed.locate_file("mlx_lm"))
    source_files = [
        source / name
        for name in (
            "models/qwen3_5.py",
            "models/qwen3_next.py",
            "tuner/lora.py",
            "tuner/utils.py",
            "tuner/trainer.py",
            "lora.py",
        )
    ]
    result = {
        "kind": "Static CPU LoRA preparation; no model loaded or training run",
        "mlx_lm_version": installed.version,
        "static_support": "qwen3_5 exposes model.layers; selected modules are Linear/QuantizedLinear and accepted by linear_to_lora_layers; training-mode GatedDeltaNet uses differentiable path. Runtime backward/memory still unmeasured.",
        "plan": plan,
        "declared_budget": declared,
        "declared_llm_plus_planned_adapter": declared_llm,
        "declared_total_plus_planned_adapter": declared_total,
        "conservative_llm_plus_planned_adapter": llm_count,
        "conservative_total_plus_planned_adapter": total,
        "within_planned_budget": True,
        "base_preference": "Pinned upstream bf16 first; local 4-bit is fallback only after measured memory infeasibility. A fallback adapter is not submission-ready or assumed portable to CUDA.",
        "bf16_weight_bytes_lower_bound": 2 * llm["unpacked_weight_and_other_elements"],
        "training_memory_estimate": None,
        "g3_passed": False,
        "training_started": False,
        "runtime_requirements": [
            "G1 selected and G3 combined gold/ASR causal audit passed",
            "Only one active model job; frozen source/provenance",
            "50 optimizer-step smoke with actual timing/memory/loss measurements",
            "Exclusive-end completion loss for training and train-heldout evaluation",
            "Batch 1, accumulation 8, LR 1e-4, 5% warmup then cosine; sequence limit from final G3 train P95 capped at 8192",
            "Translate optimizer steps to microbatches: stock MLX iterations count microbatches; flush partial accumulation at epoch end",
            "Immutable checkpoints every 100 optimizer steps; eval patience 3; exact resume needs optimizer/RNG/data-position state, not stock resume-adapter-file alone",
            "Actual adapter tensor count and CUDA conversion/parity before submission use",
        ],
        "provenance": {
            "files_sha256": {
                str(path): digest(path)
                for path in [
                    Path(__file__),
                    Path("scripts/count_model_tensors.py"),
                    Path("configs/models.json"),
                    args.model / "config.json",
                    args.model / "download-manifest.json",
                    args.asr / "download-manifest.json",
                    *source_files,
                ]
            },
            "model_headers": files,
            "header_only_note": "Header hashes establish dimensions; pin full weight-file hashes before training.",
        },
    }
    atomic_json(args.output, result)
    print(
        json.dumps(
            {
                "modules": plan["module_count"],
                "planned_adapter_parameters": adapter_count,
                "conservative_total": total,
                "training_started": False,
                "output": str(args.output),
            }
        )
    )


if __name__ == "__main__":
    main()

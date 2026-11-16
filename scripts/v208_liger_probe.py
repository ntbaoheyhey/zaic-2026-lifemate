"""I11: paired training gradients and runtime, without an optimizer update."""

from __future__ import annotations

import argparse
import contextlib
import importlib.metadata
import json
import math
import statistics
import time
from pathlib import Path
from types import MethodType


@contextlib.contextmanager
def fused_blocks(model, implementations=None):
    """Keep every Parameter and LoRA projection; restore methods even on failure."""
    if implementations is None:
        from liger_kernel.transformers.rms_norm import LigerRMSNorm
        from liger_kernel.transformers.swiglu import LigerSwiGLUMLP

        implementations = (LigerRMSNorm.forward, LigerSwiGLUMLP.forward)
    missing = object()
    originals = []
    counts = {"norm": 0, "mlp": 0}
    try:
        for module in model.modules():
            kind = type(module).__name__
            if kind not in {"Qwen3RMSNorm", "Qwen3MLP"}:
                continue
            changes = {
                "forward": MethodType(implementations[kind == "Qwen3MLP"], module)
            }
            if kind == "Qwen3RMSNorm":
                changes.update(
                    offset=0.0, casting_mode="llama", in_place=False, row_mode=None
                )
                counts["norm"] += 1
            else:
                counts["mlp"] += 1
            for name, value in changes.items():
                originals.append((module, name, module.__dict__.get(name, missing)))
                setattr(module, name, value)
        if not all(counts.values()):
            raise ValueError("Expected actual Qwen3 norm and MLP modules")
        yield counts
    finally:
        for module, name, value in reversed(originals):
            if value is missing:
                delattr(module, name)
            else:
                setattr(module, name, value)


def select_rows(rows):
    if len(rows) != 100 or len({r["id"] for r in rows}) != 100:
        raise ValueError("Require the original hundred clean G0 rows")
    ordered = sorted(rows, key=lambda r: (len(r["input_ids"]), r["id"]))
    three = [ordered[0], ordered[49], ordered[-1]]
    return three + list(reversed(three))


def verdict(records):
    if len(records) != 6 or [r["pair"] for r in records] != list(range(6)):
        raise ValueError("Require six complete paired measurements")
    seconds = {
        arm: [r[arm]["seconds"] for r in records] for arm in ("baseline", "fused")
    }
    numbers = [value for values in seconds.values() for value in values]
    numbers += [
        r[key]
        for r in records
        for key in ("loss_abs_difference", "gradient_relative_l2")
    ]
    numbers += [r[arm]["loss"] for r in records for arm in seconds]
    numbers += [r[arm]["peak_bytes"] for r in records for arm in seconds]
    if not all(math.isfinite(x) and x >= 0 for x in numbers) or min(numbers[:12]) <= 0:
        raise ValueError("Require finite measurements and positive durations")
    medians = {arm: statistics.median(values) for arm, values in seconds.items()}
    passed = (
        all(
            r["loss_abs_difference"] <= 0.001 and r["gradient_relative_l2"] <= 0.01
            for r in records
        )
        and all(
            r["fused"]["peak_bytes"] <= r["baseline"]["peak_bytes"] for r in records
        )
        and medians["fused"] <= 0.9 * medians["baseline"]
    )
    return {
        "status": "PASS_NUMERICAL_RUNTIME" if passed else "FAIL_NUMERICAL_RUNTIME",
        "median_seconds": medians,
        "pairs": records,
        "optimizer_updates": 0,
        "quality_measured": False,
        "long_run_authorized": False,
    }


def run(bundle, base, adapter, output):
    import torch
    from p2_training_runtime import configure_training_attention
    from peft import PeftModel
    from peft.helpers import disable_input_dtype_casting
    from transformers import AutoModelForCausalLM
    from v20_g0_cuda import align_adapter_inputs, assistant_logits

    config = json.loads((bundle / "config.json").read_text())
    if (
        config.get("initiative") != "I11"
        or config.get("optimizer_updates") != 0
        or config.get("backward_only") is not True
        or config.get("model", {}).get("base_model") != "Qwen/Qwen3-4B-Instruct-2507"
    ):
        raise ValueError("Require the registered no-update training diagnostic")
    if torch.cuda.device_count() != 1:
        raise ValueError("One visible GPU is required")
    rows = [
        json.loads(line)
        for line in (bundle / "training.jsonl").read_text().splitlines()
    ]
    if sorted(r["id"] for r in rows) != sorted(config["source_ids"]):
        raise ValueError("Original clean train sources changed")
    if set(config["source_ids"]) & set(config["excluded_ancestry"]):
        raise ValueError("Held-out source entered diagnostic")
    selected = select_rows(rows)
    output.mkdir(parents=True, exist_ok=False)
    torch.manual_seed(2026)
    model = AutoModelForCausalLM.from_pretrained(
        base,
        local_files_only=True,
        dtype=torch.float16,
        device_map={"": 0},
        **configure_training_attention("memory-efficient"),
    )
    model = PeftModel.from_pretrained(
        model, adapter, local_files_only=True, is_trainable=True
    )
    if any(c.lora_dropout != 0 for c in model.peft_config.values()):
        raise ValueError("Paired diagnostic requires the original dropout-free adapter")
    align_adapter_inputs(model)
    trained = {n: p for n, p in model.named_parameters() if p.requires_grad}
    if not trained or any(p.dtype != torch.float32 for p in trained.values()):
        raise ValueError("Require original FP32 trainable LoRA parameters")
    identities = {n: id(p) for n, p in model.named_parameters()}
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    model.enable_input_require_grads()
    model.config.use_cache = False
    model.train()

    def measure(row, fused):
        model.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        context = fused_blocks(model) if fused else contextlib.nullcontext()
        with context, disable_input_dtype_casting(model):
            started = time.monotonic()
            with torch.autocast("cuda", dtype=torch.float16):
                logits, labels = assistant_logits(model, row)
                loss = torch.nn.functional.cross_entropy(logits.float(), labels)
            (loss * 128.0).backward()
            torch.cuda.synchronize()
            seconds = time.monotonic() - started
        gradients = {
            n: p.grad.detach().float().cpu().div_(128.0)
            for n, p in trained.items()
            if p.grad is not None
        }
        if set(gradients) != set(trained) or not all(
            torch.isfinite(g).all() for g in gradients.values()
        ):
            raise ValueError("Missing or nonfinite LoRA gradient")
        result = {
            "loss": float(loss.detach()),
            "seconds": seconds,
            "peak_bytes": torch.cuda.max_memory_allocated(),
        }
        if not math.isfinite(result["loss"]):
            raise ValueError("Nonfinite diagnostic loss")
        del logits, loss
        model.zero_grad(set_to_none=True)
        return result, gradients

    # Warm both kernels including checkpointed backward before measured pairs.
    for row in selected[:3]:
        for fused in (False, True):
            _, gradients = measure(row, fused)
            del gradients
    records = []
    for index, row in enumerate(selected):
        pair, gradients = {}, {}
        # Alternate order; all pairs see identical weights and no optimizer step.
        for arm in ("baseline", "fused") if index % 2 == 0 else ("fused", "baseline"):
            pair[arm], gradients[arm] = measure(row, arm == "fused")
        numerator = denominator = 0.0
        for name, reference in gradients["baseline"].items():
            numerator += float((gradients["fused"][name] - reference).square().sum())
            denominator += float(reference.square().sum())
        if denominator <= 0:
            raise ValueError("Degenerate reference gradients")
        del gradients
        record = {
            "pair": index,
            "id": row["id"],
            "tokens": len(row["input_ids"]),
            **pair,
            "loss_abs_difference": abs(
                pair["fused"]["loss"] - pair["baseline"]["loss"]
            ),
            "gradient_relative_l2": math.sqrt(numerator / denominator),
        }
        records.append(record)
        with (output / "pairs.jsonl").open("a") as stream:
            stream.write(json.dumps(record) + "\n")
        print(json.dumps({"pair": index, "complete": True}), flush=True)
    if {n: id(p) for n, p in model.named_parameters()} != identities:
        raise ValueError("Kernel transform replaced trained parameters")
    result = verdict(records)
    result["parameter_objects_preserved"] = True
    result["gradients_checked"] = sum(p.numel() for p in trained.values())
    result["runtime"] = {
        "torch": torch.__version__,
        "liger-kernel": importlib.metadata.version("liger-kernel"),
        "gpu": torch.cuda.get_device_name(0),
        "fp32_adapters": True,
        "loss_scale": 128.0,
        "gradient_checkpointing": "non-reentrant",
        "warmup": "all three distinct lengths, both arms",
    }
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.bundle, args.base, args.adapter, args.output)))


if __name__ == "__main__":
    main()

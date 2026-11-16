"""Independent FP16 CUDA feasibility probe after the Mac parity failures.

Only the final full-attention block receives LoRA. Each diagnostic update is
restored before the next input; this command never saves a trained candidate.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import time
from pathlib import Path

from lifemate.run_io import atomic_json, timestamp

KEYS = (
    "self_attn.q_proj",
    "self_attn.k_proj",
    "self_attn.v_proj",
    "self_attn.o_proj",
    "mlp.gate_proj",
    "mlp.up_proj",
    "mlp.down_proj",
)


def attach_final_adapter(model):
    import torch
    from peft import LoraConfig, TaskType, get_peft_model

    layers = model.model.language_model.layers
    if len(layers) != 32 or not hasattr(layers[-1], "self_attn"):
        raise ValueError("Expected Qwen3.5 final full-attention block")
    targets = [f"model.language_model.layers.31.{key}" for key in KEYS]
    modules = dict(model.named_modules())
    if any(not isinstance(modules.get(key), torch.nn.Linear) for key in targets):
        raise ValueError("Final-block projection topology differs")
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=4,
            lora_alpha=4,
            lora_dropout=0.0,
            target_modules=targets,
            bias="none",
        ),
    )
    model.eval()
    # Prefix parameters and inputs stay frozen; no enable_input_require_grads.
    layers[-1].train()
    params = dict(model.named_parameters())
    trained = {key: value for key, value in params.items() if value.requires_grad}
    if (
        len(trained) != 14
        or any(
            ".layers.31." not in key
            or not (".lora_A." in key or ".lora_B." in key)
            or value.dtype != torch.float32
            for key, value in trained.items()
        )
        or any(layer.training for layer in layers[:-1])
    ):
        raise ValueError("Only fourteen FP32 final-block adapter tensors may train")
    return model, trained


def completion_loss(model, tokens, offset):
    from torch.nn import functional as F

    if tokens.ndim != 1 or not 0 < offset < tokens.numel():
        raise ValueError("Require a complete nonempty completion")
    count = tokens.numel() - offset
    result = model(
        input_ids=tokens[:-1].unsqueeze(0), use_cache=False, logits_to_keep=count
    )
    if result.logits.shape[:2] != (1, count):
        raise ValueError("Completion-only vocabulary head shape differs")
    return F.cross_entropy(
        result.logits.float().reshape(-1, result.logits.shape[-1]),
        tokens[offset:].to(result.logits.device),
    )


def audit_probe(model, trained, tokens, offset, *, synchronize=lambda: None):
    """Compare no-grad/grad forwards, update adapters once, then restore exactly."""
    import torch

    all_params = dict(model.named_parameters())
    before = {key: value.detach().clone() for key, value in trained.items()}
    frozen_versions = {
        key: value._version
        for key, value in all_params.items()
        if not value.requires_grad
    }
    start = time.monotonic()
    try:
        model.zero_grad(set_to_none=True)
        with torch.no_grad():
            reference = completion_loss(model, tokens, offset)
        loss = completion_loss(model, tokens, offset)
        loss.backward()
        synchronize()
        finite = all(
            value.grad is not None and torch.isfinite(value.grad).all().item()
            for value in trained.values()
        )
        norm = math.sqrt(
            sum(
                float(value.grad.double().square().sum())
                for value in trained.values()
                if value.grad is not None
            )
        )
        relative = abs(loss.item() - reference.item()) / max(
            abs(reference.item()), 1e-12
        )
        prefix_unchanged = all(
            all_params[key]._version == value and all_params[key].grad is None
            for key, value in frozen_versions.items()
        )
        if not (finite and norm > 0 and relative <= 1e-3 and prefix_unchanged):
            return {
                "gate_pass": False,
                "reference_loss": reference.item(),
                "loss": loss.item(),
                "loss_relative": relative,
                "finite_gradients": finite,
                "gradient_l2": norm,
                "frozen_parameters_unchanged": prefix_unchanged,
                "seconds": time.monotonic() - start,
            }
        torch.optim.SGD(trained.values(), lr=1e-4).step()
        synchronize()
        changed = sum(
            not torch.equal(value.detach(), before[key])
            for key, value in trained.items()
        )
        finite_after = all(torch.isfinite(p).all().item() for p in trained.values())
        return {
            "gate_pass": changed > 0 and finite_after,
            "reference_loss": reference.item(),
            "loss": loss.item(),
            "loss_relative": relative,
            "finite_gradients": finite,
            "gradient_l2": norm,
            "changed_adapter_tensors": changed,
            "finite_updated_adapters": finite_after,
            "frozen_parameters_unchanged": prefix_unchanged,
            "seconds": time.monotonic() - start,
        }
    finally:
        with torch.no_grad():
            for key, value in trained.items():
                value.copy_(before[key])
        model.zero_grad(set_to_none=True)
        if any(
            not torch.equal(value.detach(), before[key])
            for key, value in trained.items()
        ):
            raise RuntimeError("Diagnostic adapters did not restore exactly")


def tensor_fingerprint(parameters):
    """Stream frozen tensors to CPU; never retain a second complete model."""
    import torch

    value = hashlib.sha256()
    for key, parameter in parameters:
        if parameter.requires_grad:
            continue
        value.update(key.encode())
        value.update(str((tuple(parameter.shape), parameter.dtype)).encode())
        value.update(
            parameter.detach().contiguous().view(torch.uint8).cpu().numpy().tobytes()
        )
    return value.hexdigest()


def run(bundle, input_root, output):
    import torch
    from completion_dataset import RawCompletionDataset
    from fla_conv_runtime import install_fla_convolution
    from r11_generate_cuda import locate_model
    from r11_rationalize import digest

    from lifemate.backends import TransformersBackend
    from lifemate.data import read_jsonl

    manifest = verify_bundle(bundle)
    if output.exists() or not Path("/kaggle").is_dir():
        raise ValueError("Fresh Kaggle diagnostic output required")
    if torch.cuda.device_count() != 2 or any(
        "T4" not in torch.cuda.get_device_name(i) for i in range(2)
    ):
        raise ValueError("Independent CUDA gate requires T4 x2")
    output.mkdir(parents=True)
    record = {
        "time": timestamp(),
        "status": "running",
        "bundle_sha256": digest(bundle / "cuda-probe.json"),
        "job": manifest["job"],
        "quality_claim": False,
        "training_candidate_saved": False,
        "gpu": [torch.cuda.get_device_name(i) for i in range(2)],
        "runtime": {
            name: importlib.metadata.version(name) for name in manifest["requirements"]
        },
        "stages": {},
    }
    atomic_json(output / "run.json", record)
    started = time.monotonic()
    try:
        for name, expected in manifest["requirements"].items():
            if record["runtime"][name].split("+")[0] != expected:
                raise ValueError("Runtime differs from pinned probe requirements")
        record["convolution"] = install_fla_convolution()
        model_path = locate_model(input_root, manifest["model"])
        backend = TransformersBackend(
            str(model_path), cuda_attention="memory-efficient", precision="float16"
        )
        model, trained = attach_final_adapter(backend.model)
        record["base_parameters"] = sum(p.numel() for p in model.parameters()) - sum(
            p.numel() for p in trained.values()
        )
        record["adapter_parameters"] = sum(p.numel() for p in trained.values())
        if (
            record["adapter_parameters"] != 239616
            or record["base_parameters"] + record["adapter_parameters"] >= 5_000_000_000
            or record["base_parameters"]
            + record["adapter_parameters"]
            + manifest["asr_parameters"]
            >= 6_000_000_000
        ):
            raise ValueError("Actual model/adapter parameter budget differs")
        rows = read_jsonl(bundle / "pairs.jsonl")
        dataset = RawCompletionDataset(
            rows, backend.tokenizer, manifest["allowed_sources"], 8072
        )
        if len(dataset) != 2 or dataset.dropped_long:
            raise ValueError("Require exactly the two complete selected train pairs")
        whole = [dataset.process(row) for row in rows]
        base = backend.tokenizer.encode(
            "Hãy bật đèn phòng khách và báo lại kết quả. ", add_special_tokens=False
        )
        probes = [
            ("tiny32", (base * 32)[:32], 16),
            ("tiny128", (base * 128)[:128], 64),
        ] + [
            (name, tokens, offset)
            for name, (tokens, offset) in zip(
                ("whole_min", "whole_max"), whole, strict=True
            )
        ]
        record["frozen_before"] = tensor_fingerprint(model.named_parameters())

        def sync():
            for device in range(2):
                torch.cuda.synchronize(device)

        for stage, tokens, offset in probes:
            if time.monotonic() - started >= manifest["worker_seconds"] - 90:
                raise TimeoutError("Independent CUDA diagnostic budget exhausted")
            result = audit_probe(
                model,
                trained,
                torch.tensor(tokens, device=model.device),
                offset,
                synchronize=sync,
            )
            result.update(tokens=len(tokens), completion_tokens=len(tokens) - offset)
            record["stages"][stage] = result
            atomic_json(output / "run.json", record)
            if not result["gate_pass"]:
                raise ValueError(f"Independent CUDA stage failed: {stage}")
        record["frozen_after"] = tensor_fingerprint(model.named_parameters())
        if record["frozen_before"] != record["frozen_after"]:
            raise ValueError("Frozen model bytes changed")
        record["status"] = "complete"
        record["gate_pass"] = True
    except BaseException as error:
        record.update(status="failed", gate_pass=False, error=repr(error))
        raise
    finally:
        record.update(
            finished_at=timestamp(), elapsed_seconds=time.monotonic() - started
        )
        atomic_json(output / "run.json", record)
    return record


def verify_bundle(bundle):
    from r11_rationalize import digest

    from lifemate.data import read_jsonl

    bundle = Path(bundle)
    manifest = json.loads((bundle / "cuda-probe.json").read_text())
    actual = {
        str(p.relative_to(bundle))
        for p in bundle.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.name != "cuda-probe.json"
    }
    if actual != set(manifest["files_sha256"]):
        raise ValueError("Unlisted or missing probe input")
    for name, expected in manifest["files_sha256"].items():
        path = (bundle / name).resolve()
        if not path.is_relative_to(bundle.resolve()) or digest(path) != expected:
            raise ValueError("Probe input fingerprint changed")
    rows = read_jsonl(bundle / "pairs.jsonl")
    if (
        len(rows) != 2
        or [row["id"] for row in rows] != manifest["selected_ids"]
        or any(
            row["source_id"] not in manifest["allowed_sources"]
            or "label" in row
            or "final_state" in row
            for row in rows
        )
    ):
        raise ValueError("Probe must use the two selected original train pairs only")
    if manifest["worker_seconds"] > 600 or manifest["maximum_notebook_seconds"] > 900:
        raise ValueError("Probe budget exceeds the independently reserved pilot share")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "input-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.bundle, args.input_root, args.output)


if __name__ == "__main__":
    main()

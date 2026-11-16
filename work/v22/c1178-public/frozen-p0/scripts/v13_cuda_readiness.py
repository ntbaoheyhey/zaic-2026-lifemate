"""Label-free numerical readiness only; no corpus reader or training CLI.

The GPU entry point requires a separately reviewed launch manifest. Random
integer sequences exercise the accepted training core, not task performance.
No checkpoint produced here is a student or a release candidate.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import random
import time
from pathlib import Path
from unittest.mock import patch

from multi_epoch_plan import build_plan
from train_lora_cuda import digest

PAYLOAD_FILES = {
    "config.json",
    "synthetic.json",
    "vocabulary.json",
    "requirements.txt",
    "v13_cuda_readiness.py",
    "multi_epoch_cuda.py",
    "multi_epoch_plan.py",
    "train_lora_cuda.py",
    "completion_dataset.py",
    "autopilot_state.py",
    "p2_fla_runtime.py",
    "p2_training_runtime.py",
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def value_sha(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def synthetic_sequences(vocabulary, special_ids, seed=2026):
    """Sample only from the pinned tokenizer vocabulary; never tokenize text."""
    if seed != 2026 or type(seed) is not int:
        raise ValueError("Frozen seed required")
    vocabulary, special_ids = sorted(set(vocabulary)), sorted(set(special_ids))
    if not vocabulary or any(type(x) is not int or x < 0 for x in vocabulary):
        raise ValueError("Invalid vocabulary")
    if any(type(x) is not int or x < 0 for x in special_ids):
        raise ValueError("Invalid special token IDs")
    allowed = sorted(set(vocabulary) - set(special_ids))
    if len(allowed) < 2:
        raise ValueError("Ordinary vocabulary required")
    rng = random.Random(seed)
    rows = []
    for length in (128, 4096, 9000):
        for count in (2, 64 if length == 128 else 128):
            tokens = [rng.choice(allowed) for _ in range(length)]
            rows.append(
                {
                    "id": f"random-{length}-{count}",
                    "length": length,
                    "offset": length - count,
                    "tokens": tokens,
                    "tokens_sha256": value_sha(tokens),
                }
            )
    return {
        "seed": seed,
        "policy": "sorted-ordinary-vocab-python-random-choice-v1",
        "vocabulary_sha256": value_sha(vocabulary),
        "special_ids": special_ids,
        "allowed_sha256": value_sha(allowed),
        "allowed_count": len(allowed),
        "rows": rows,
    }


def verify_sequences(document, vocabulary, special_ids):
    if document != synthetic_sequences(vocabulary, special_ids):
        raise ValueError("Random sequences differ from frozen generator")


def canonical_tokenizer(model_path, model_files):
    """Read the pinned token declarations, independent of tokenizer API versions.

    ``all_special_ids`` omits some declared AddedTokens in both observed
    Transformers versions. Exclude every declared special, including TTS tokens
    absent from the named special-token attributes.
    """
    model_path = Path(model_path)
    documents = {}
    for name in ("tokenizer.json", "tokenizer_config.json"):
        if name not in model_files or digest(model_path / name) != model_files[name]:
            raise ValueError("Tokenizer file pin mismatch")
        documents[name] = json.loads((model_path / name).read_text())
    raw, config = documents["tokenizer.json"], documents["tokenizer_config.json"]
    vocabulary = dict(raw["model"]["vocab"])
    declarations = {}
    added = list(raw["added_tokens"]) + [
        dict(item, id=int(key)) for key, item in config["added_tokens_decoder"].items()
    ]
    for item in added:
        token, index, special = item["content"], item["id"], item["special"]
        if type(index) is not int or type(special) is not bool:
            raise ValueError("Invalid token declaration")
        if token in vocabulary and vocabulary[token] != index:
            raise ValueError("Conflicting token identity")
        declaration = (token, special)
        if index in declarations and declarations[index] != declaration:
            raise ValueError("Conflicting token declaration")
        vocabulary[token] = index
        declarations[index] = declaration
    if any(type(i) is not int or i < 0 for i in vocabulary.values()) or len(
        set(vocabulary.values())
    ) != len(vocabulary):
        raise ValueError("Invalid canonical vocabulary")
    special_ids = {index for index, (_, special) in declarations.items() if special}
    named = [
        config.get(key)
        for key in (
            "bos_token",
            "eos_token",
            "pad_token",
            "unk_token",
            "sep_token",
            "cls_token",
            "mask_token",
        )
    ]
    named += config.get("additional_special_tokens", [])
    named += list(config.get("extra_special_tokens", {}).values())
    for token in named:
        if token is None:
            continue
        if isinstance(token, dict):
            token = token["content"]
        if token not in vocabulary:
            raise ValueError("Named special token missing from vocabulary")
        special_ids.add(vocabulary[token])
    return vocabulary, sorted(special_ids)


def verify_runtime_tokenizer(document, tokenizer, model_path, model_files):
    """Check canonical regeneration and runtime identity before any model load."""
    vocabulary, special_ids = canonical_tokenizer(model_path, model_files)
    if tokenizer.get_vocab() != vocabulary:
        raise ValueError("Runtime vocabulary differs from pinned declarations")
    runtime_special = set(tokenizer.all_special_ids)
    if not runtime_special <= set(special_ids):
        raise ValueError("Runtime reports an undeclared special token")
    verify_sequences(document, vocabulary.values(), special_ids)
    if any(set(row["tokens"]) & set(special_ids) for row in document["rows"]):
        raise ValueError("Synthetic array contains a declared special token")
    return {
        "vocabulary_count": len(vocabulary),
        "vocabulary_sha256": value_sha(vocabulary),
        "canonical_special_ids": special_ids,
        "runtime_special_ids": sorted(runtime_special),
        "runtime_omitted_special_ids": sorted(set(special_ids) - runtime_special),
        "tokenizer_files_sha256": {
            name: model_files[name]
            for name in ("tokenizer.json", "tokenizer_config.json")
        },
    }


def verify_payload(root):
    """Closed file inventory, with complete deterministic sequence regeneration."""
    root = Path(root).resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    actual = {
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    if set(manifest["files_sha256"]) != PAYLOAD_FILES or actual != PAYLOAD_FILES | {
        "manifest.json"
    }:
        raise ValueError("Unexpected payload file; no corpus inputs permitted")
    for name, expected in manifest["files_sha256"].items():
        path = root / name
        if (
            path.is_symlink()
            or not path.resolve().is_relative_to(root)
            or digest(path) != expected
        ):
            raise ValueError("Payload integrity failed")
    config = json.loads((root / "config.json").read_text())
    if (
        config["ticket"] not in {"T-025", "T-030"}
        or config["purpose"] != "random-token-readiness-only"
    ):
        raise ValueError("Not an approved label-free readiness payload")
    vocabulary = json.loads((root / "vocabulary.json").read_text())
    document = json.loads((root / "synthetic.json").read_text())
    verify_sequences(document, vocabulary["ids"], vocabulary["special_ids"])
    return config, document


def plan_for(rows, epochs, pins):
    return build_plan(
        [{"id": row["id"], "source_id": "synthetic-prng"} for row in rows],
        epochs=epochs,
        accumulation=2,
        seed=2026,
        peak_lr=1e-4,
        pins=pins,
    )


def tensor_sha(tensor):
    import torch

    raw = tensor.detach().cpu().contiguous().view(-1).view(torch.uint8)
    return hashlib.sha256(raw.numpy().tobytes()).hexdigest()


def frozen_fingerprint(model):
    """Include NF4 auxiliary quantization tensors, not just packed parameters."""
    import torch

    def encode(value):
        if isinstance(value, torch.Tensor):
            return [list(value.shape), str(value.dtype), tensor_sha(value)]
        if isinstance(value, dict):
            return {key: encode(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [encode(item) for item in value]
        if isinstance(value, torch.dtype):
            return str(value)
        if value is None or type(value) in (str, bool, int, float):
            return value
        raise TypeError(f"Unsupported quantization metadata: {type(value)}")

    values = {}
    for name, parameter in model.named_parameters():
        if parameter.requires_grad:
            continue
        values[name] = encode(parameter)
        state = getattr(parameter, "quant_state", None)
        if state is not None:
            values[name + ":quant_state"] = encode(state.as_dict(packed=False))
    for name, buffer in model.named_buffers():
        values["buffer:" + name] = encode(buffer)
    return {"sha256": value_sha(values), "tensors": values}


def capture_initial(model):
    import torch

    return {
        "trainable": {
            n: p.detach().cpu().clone()
            for n, p in model.named_parameters()
            if p.requires_grad
        },
        "python_rng": random.getstate(),
        "torch_rng": torch.get_rng_state().clone(),
        "cuda_rng": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [],
    }


def reset_initial(model, initial):
    import torch

    trained = {n: p for n, p in model.named_parameters() if p.requires_grad}
    if set(trained) != set(initial["trainable"]):
        raise ValueError("Trainable names changed")
    with torch.no_grad():
        for name, parameter in trained.items():
            parameter.copy_(initial["trainable"][name])
    model.zero_grad(set_to_none=True)
    random.setstate(initial["python_rng"])
    torch.set_rng_state(initial["torch_rng"])
    if initial["cuda_rng"]:
        torch.cuda.set_rng_state_all(initial["cuda_rng"])


def initial_parity(model, examples, device, dtype):
    """Keep train/checkpoint mode, disable only dropout for paired forwards."""
    import torch
    from train_lora_cuda import completion_loss

    dropouts = [(m, m.p) for m in model.modules() if isinstance(m, torch.nn.Dropout)]
    initial = capture_initial(model)
    results = []
    model.train()
    try:
        for module, _ in dropouts:
            module.p = 0
        for tokens, offset in examples:
            values = []
            for grad_enabled in (False, True):
                reset_initial(model, initial)
                context = torch.autocast(torch.device(device).type, dtype=dtype)
                with torch.set_grad_enabled(grad_enabled), context:
                    loss, count = completion_loss(
                        model, torch.tensor(tokens, device=device), offset
                    )
                values.append(float(loss.detach()))
                del loss
            reference, actual = values
            relative = abs(actual - reference) / max(abs(reference), 1e-12)
            row = {
                "reference_loss": reference,
                "grad_forward_loss": actual,
                "relative_difference": relative,
                "target_count": count,
            }
            if not all(math.isfinite(x) for x in values) or relative > 1e-3:
                raise ValueError("Initial forward parity failed: " + canonical(row))
            results.append(row)
    finally:
        for module, probability in dropouts:
            module.p = probability
        reset_initial(model, initial)
    return results


def observed_run(
    model,
    examples,
    plan,
    output,
    *,
    provenance,
    reduction,
    device,
    dtype,
    resume=None,
    stop_after=None,
):
    """Observe the unchanged T022 core; stop before an invalid optimizer step."""
    import multi_epoch_cuda as core
    import torch

    observations = {"losses": [], "gradients": [], "scaler_skips": 0}
    trained = {n: p for n, p in model.named_parameters() if p.requires_grad}
    before = {n: tensor_sha(p) for n, p in trained.items()}
    fixed = frozen_fingerprint(model)
    raw_loss = core.completion_loss

    def observed_loss(*args):
        loss, count = raw_loss(*args)
        value = float(loss.detach())
        observations["losses"].append({"loss": value, "target_count": count})
        if not math.isfinite(value):
            raise ValueError("Nonfinite synthetic loss")
        return loss, count

    class ObservedScaler(torch.amp.GradScaler):
        def step(self, optimizer, *args, **kwargs):
            self.unscale_(optimizer)
            gradients = [p.grad for p in trained.values()]
            finite = sum(
                g is not None and bool(torch.isfinite(g).all()) for g in gradients
            )
            nonzero = sum(
                g is not None and bool(torch.count_nonzero(g)) for g in gradients
            )
            row = {
                "tensor_count": len(gradients),
                "finite_tensors": finite,
                "nonzero_tensors": nonzero,
                "nonzero_tensor_fraction": nonzero / len(gradients),
                "scale": self.get_scale(),
            }
            observations["gradients"].append(row)
            if finite != len(gradients) or not nonzero:
                raise ValueError("Nonfinite, missing or all-zero adapter gradients")
            return super().step(optimizer, *args, **kwargs)

        def update(self, new_scale=None):
            scale = self.get_scale()
            super().update(new_scale)
            if self.get_scale() < scale:
                observations["scaler_skips"] += 1
                raise ValueError("AMP skipped a synthetic update")

    scaler = ObservedScaler(torch.device(device).type, init_scale=128)
    gpu = torch.device(device).type == "cuda"
    if gpu:
        for index in range(torch.cuda.device_count()):
            torch.cuda.reset_peak_memory_stats(index)
    started = time.monotonic()
    try:
        with patch.object(core, "completion_loss", observed_loss):
            result = core.train_epochs(
                model,
                examples,
                plan,
                output=output,
                provenance=provenance,
                checkpoint_attempts=list(range(plan.total_groups + 1)),
                loss_reduction=reduction,
                device=device,
                dtype=dtype,
                scaler=scaler,
                resume=resume,
                stop_after=stop_after,
            )
    except Exception as exc:
        observations["error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        observations["seconds"] = time.monotonic() - started
        observations["memory_gib"] = (
            [
                {
                    "gpu": index,
                    "allocated_peak": torch.cuda.max_memory_allocated(index) / 2**30,
                    "reserved_peak": torch.cuda.max_memory_reserved(index) / 2**30,
                }
                for index in range(torch.cuda.device_count())
            ]
            if gpu
            else []
        )
        observations["frozen_before"] = fixed["sha256"]
        observations["frozen_after"] = frozen_fingerprint(model)["sha256"]
        observations["changed_adapter_tensors"] = sum(
            tensor_sha(p) != before[n] for n, p in trained.items()
        )
        output = Path(output)
        output.mkdir(parents=True, exist_ok=True)
        suffix = "resume" if resume else "initial"
        with (output / f"observations-{suffix}.json").open("x") as stream:
            stream.write(canonical(observations) + "\n")
    if observations["frozen_before"] != observations["frozen_after"]:
        raise ValueError("Frozen tensor or quantization metadata changed")
    if not observations["changed_adapter_tensors"]:
        raise ValueError("No adapter changed")
    return {"core": result, "observations": observations}


def exact_equal(left, right):
    import torch

    if type(left) is not type(right):
        return False
    if isinstance(left, torch.Tensor):
        return (
            left.dtype == right.dtype
            and left.shape == right.shape
            and torch.equal(left, right)
        )
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            exact_equal(left[k], right[k]) for k in left
        )
    if isinstance(left, (tuple, list)):
        return len(left) == len(right) and all(
            exact_equal(a, b) for a, b in zip(left, right, strict=True)
        )
    return left == right


def compare_checkpoints(left, right):
    import torch

    left, right = Path(left), Path(right)
    metadata = [json.loads((p / "checkpoint.json").read_text()) for p in (left, right)]
    for path, document in zip((left, right), metadata, strict=True):
        if digest(path / "state.pt") != document["state_sha256"]:
            raise ValueError("Checkpoint payload integrity failed")
    states = [
        torch.load(p / "state.pt", map_location="cpu", weights_only=True)
        for p in (left, right)
    ]
    results = {key: exact_equal(states[0][key], states[1][key]) for key in states[0]}
    results["metadata"] = exact_equal(
        {k: v for k, v in metadata[0].items() if k != "state_sha256"},
        {k: v for k, v in metadata[1].items() if k != "state_sha256"},
    )
    if set(states[0]) != set(states[1]) or not all(results.values()):
        raise ValueError(
            "Same-runtime exact continuation failed: " + canonical(results)
        )
    return results


def load_foundation(model_path, manifest):
    """Historical NF4/FP16 loader, with exact versions and module identity."""
    import torch
    from p2_fla_runtime import configure_training_attention
    from peft import LoraConfig, TaskType, get_peft_model
    from train_lora_cuda import (
        layer_device_map,
        logical_parameter_count,
        selected_modules,
    )
    from transformers import AutoConfig, AutoModelForMultimodalLM, BitsAndBytesConfig

    if torch.cuda.device_count() != 2 or any(
        torch.cuda.get_device_capability(i) != (7, 5)
        or "T4" not in torch.cuda.get_device_name(i)
        for i in range(2)
    ):
        raise ValueError("Exactly two T4 devices required")
    for name, version in manifest["packages"].items():
        if importlib.metadata.version(name) != version:
            raise ValueError("Package differs: " + name)
    model_path = Path(model_path)
    for name, expected in manifest["model_files"].items():
        if Path(name).name != name or digest(model_path / name) != expected:
            raise ValueError("Foundation file mismatch")
    config = AutoConfig.from_pretrained(
        model_path, local_files_only=True, trust_remote_code=False
    )
    if config.model_type != "qwen3_5" or config.text_config.num_hidden_layers != 32:
        raise ValueError("Foundation architecture differs")
    random.seed(2026)
    torch.manual_seed(2026)
    torch.cuda.manual_seed_all(2026)
    torch.backends.cuda.matmul.allow_tf32 = False
    loading = configure_training_attention("memory-efficient")
    loading["quantization_config"] = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_use_double_quant=False,
    )
    loading["device_map"] = layer_device_map(32, 2)
    model = AutoModelForMultimodalLM.from_pretrained(
        model_path,
        dtype=torch.float16,
        local_files_only=True,
        trust_remote_code=False,
        **loading,
    )
    base_count = logical_parameter_count(model.parameters())
    if not getattr(model, "is_loaded_in_4bit", False) or base_count != 4539265536:
        raise ValueError("Historical NF4 foundation mismatch")
    lora = manifest["lora"]
    if {k: lora[k] for k in ("rank", "alpha", "dropout")} != {
        "rank": 16,
        "alpha": 32,
        "dropout": 0.05,
    }:
        raise ValueError("Historical LoRA recipe differs")
    modules = selected_modules(
        [
            name
            for name, module in model.named_modules()
            if isinstance(module, torch.nn.Linear)
        ],
        lora["keys"],
        32,
        16,
    )
    if len(modules) != 124 or modules != manifest["selected_modules"]:
        raise ValueError("Selected module mapping differs")
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=16,
            lora_alpha=32,
            lora_dropout=0.05,
            target_modules=modules,
            bias="none",
        ),
    )
    trainable = [p for p in model.parameters() if p.requires_grad]
    count = sum(p.numel() for p in trainable)
    if count != 16232448 or any(p.dtype != torch.float32 for p in trainable):
        raise ValueError("FP32 adapter parameter audit failed")
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    model.enable_input_require_grads()
    model.config.use_cache = False
    model.train()
    return model, {
        "model_class": type(model).__module__ + "." + type(model).__qualname__,
        "base_parameters": base_count,
        "adapter_parameters": count,
        "model_only_parameters": base_count + count,
        "base_quantization": "nf4",
        "compute_dtype": "torch.float16",
        "adapter_dtype": "torch.float32",
        "placement": model.hf_device_map,
        "selected_modules": modules,
        "packages": manifest["packages"],
        "gpus": [torch.cuda.get_device_name(i) for i in range(2)],
    }


def run_ladder(model, document, output, provenance, *, device, dtype):
    """Six one-group runs then exact two-group continuations for both reductions."""
    output = Path(output)
    output.mkdir(exist_ok=False, parents=True)
    initial = capture_initial(model)
    fixed = frozen_fingerprint(model)
    stages = []
    pins = {
        "data": value_sha(document),
        "code": digest(Path(__file__)),
        "render": value_sha("random-integers-only"),
    }
    started = time.monotonic()

    def record(row):
        stages.append(row)
        with (output / "journal.jsonl").open("a") as stream:
            stream.write(canonical(row) + "\n")
            stream.flush()

    try:
        for length in (128, 4096, 9000):
            rows = [r for r in document["rows"] if r["length"] == length]
            examples = [(r["tokens"], r["offset"]) for r in rows]
            if len(examples) != 2:
                raise ValueError("Frozen length membership differs")
            reset_initial(model, initial)
            parity = initial_parity(model, examples, device, dtype)
            record({"stage": f"parity-{length}", "result": parity})
            for reduction in ("sequence_mean", "token_mean"):
                reset_initial(model, initial)
                result = observed_run(
                    model,
                    examples,
                    plan_for(rows, 1, pins),
                    output / f"{length}-{reduction}",
                    provenance=provenance,
                    reduction=reduction,
                    device=device,
                    dtype=dtype,
                )
                record({"stage": f"update-{length}-{reduction}", "result": result})
            if frozen_fingerprint(model) != fixed:
                raise ValueError("Frozen foundation changed during ladder")
        # rows/examples are the exact same frozen 9000-token pair, two epochs.
        plan = plan_for(rows, 2, pins)
        for reduction in ("sequence_mean", "token_mean"):
            full = output / f"continuation-{reduction}-full"
            resumed = output / f"continuation-{reduction}-resumed"
            for path, stop in ((full, None), (resumed, 1)):
                reset_initial(model, initial)
                observed_run(
                    model,
                    examples,
                    plan,
                    path,
                    provenance=provenance,
                    reduction=reduction,
                    device=device,
                    dtype=dtype,
                    stop_after=stop,
                )
            # Discard the live adapter/RNG state before restoring the checkpoint.
            reset_initial(model, initial)
            observed_run(
                model,
                examples,
                plan,
                resumed,
                provenance=provenance,
                reduction=reduction,
                device=device,
                dtype=dtype,
                resume=resumed / "attempt-000001",
            )
            record(
                {
                    "stage": f"continuation-{reduction}",
                    "exact": compare_checkpoints(
                        full / "attempt-000002", resumed / "attempt-000002"
                    ),
                }
            )
        if frozen_fingerprint(model) != fixed:
            raise ValueError("Frozen foundation changed during continuation")
        report = {"passed": True, "stages": stages, "frozen_sha256": fixed["sha256"]}
    except Exception as exc:
        report = {
            "passed": False,
            "stages": stages,
            "error": {"type": type(exc).__name__, "message": str(exc)},
        }
        raise
    finally:
        report["seconds"] = time.monotonic() - started
        report["quality_claim"] = False
        with (output / "report.json").open("x") as stream:
            stream.write(canonical(report) + "\n")
    return report


def main():
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--approved-manifest-sha", required=True)
    args = parser.parse_args()
    if digest(args.bundle / "manifest.json") != args.approved_manifest_sha:
        raise ValueError("Launch manifest differs from independently approved pin")
    config, document = verify_payload(args.bundle)
    if Path(__file__).resolve().parent != args.bundle.resolve():
        raise ValueError("Execute only the pinned payload code")
    if args.output.exists():
        raise FileExistsError(args.output)
    import torch
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    tokenizer_audit = verify_runtime_tokenizer(
        document, tokenizer, args.model, config["model_files"]
    )
    runtime = {
        "python": sys.version,
        "fullpip": {
            d.metadata["Name"]: d.version for d in importlib.metadata.distributions()
        },
        "manifest_sha256": args.approved_manifest_sha,
        "tokenizer_contract": tokenizer_audit,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.with_suffix(".preload.json").open("x") as stream:
        stream.write(canonical(runtime) + "\n")
    try:
        model, audit = load_foundation(args.model, config)
    except Exception as exc:
        with args.output.with_suffix(".load-error.json").open("x") as stream:
            stream.write(
                canonical({"type": type(exc).__name__, "message": str(exc)}) + "\n"
            )
        raise
    runtime.update(audit)
    with args.output.with_suffix(".runtime.json").open("x") as stream:
        stream.write(canonical(runtime) + "\n")
    run_ladder(
        model,
        document,
        args.output,
        {"manifest_sha256": args.approved_manifest_sha},
        device="cuda:0",
        dtype=torch.float16,
    )


if __name__ == "__main__":
    main()

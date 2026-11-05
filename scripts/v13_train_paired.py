"""Frozen paired-training entry point; local preparation is not launch approval.

Preflight reads tokenizers and local TRAIN artifacts only. Training requires an
independently approved exact bundle and explicit target-route/readiness gates.
The reviewed loader, plan, objective and strict observer remain unchanged.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from autopilot_state import atomic_write
from completion_dataset import RawCompletionDataset
from multi_epoch_plan import restore_plan
from train_lora_cuda import digest
from v13_cuda_readiness import canonical_tokenizer, value_sha

ARMS = {
    "e5-sequence": ("e5", "sequence_mean"),
    "mmr-sequence": ("mmr", "sequence_mean"),
    "e5-token": ("e5", "token_mean"),
}
REVIEWED_SOURCES = {
    "scripts/" + name + ".py"
    for name in [
        "autopilot_state",
        "completion_dataset",
        "multi_epoch_cuda",
        "multi_epoch_plan",
        "p2_fla_runtime",
        "p2_training_runtime",
        "strict_training_observer",
        "train_lora_cuda",
        "v13_cuda_readiness",
    ]
} | {
    "src/lifemate/" + name + ".py"
    for name in ["prompt_render", "fewshot", "native_agent"]
}


def verify_configuration(config, runtime):
    expected = {
        "seed": 2026,
        "epochs": 1,
        "accumulation": 8,
        "initial_loss_scale": 128,
        "context_limit": 16384,
        "quantization": "nf4",
        "compute_dtype": "float16",
        "adapter_dtype": "float32",
        "gradient_checkpointing": True,
        "linear_attention_backend": "fla-0.6.0",
        "cuda_attention": "memory-efficient",
        "placement": "two-gpu-layer-split",
        "drop_truncate_policy": "refuse",
        "final_checkpoint_attempt": 307,
        "optimizer": {"name": "AdamW", "peak_lr": 1e-4, "weight_decay": 0},
    }
    if any(config.get(k) != v for k, v in expected.items()):
        raise ValueError("Effective numerical recipe differs")
    if set(config["source_sha256"]) != REVIEWED_SOURCES:
        raise ValueError("Complete reviewed source pins required")
    for key in ["packages", "model_files", "lora", "selected_modules"]:
        if config[key] != runtime[key]:
            raise ValueError("Pinned readiness runtime differs: " + key)
    if config["foundation"] != runtime["model"]:
        raise ValueError("Pinned foundation revision differs")


def read_json(path):
    return json.loads(Path(path).read_text())


def member(root, name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("Bundle members must be relative and contained")
    result = Path(root) / path
    if result.is_symlink() or not result.resolve().is_relative_to(Path(root).resolve()):
        raise ValueError("Bundle member escapes or is a symlink")
    return result


def verify_bundle(root, expected_sha):
    root = Path(root)
    if digest(root / "manifest.json") != expected_sha:
        raise ValueError("Bundle manifest differs from reviewed identity")
    manifest = read_json(root / "manifest.json")
    if manifest["version"] != 1 or set(manifest["arms"]) != set(ARMS):
        raise ValueError("Unexpected paired execution manifest")
    actual = {
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and not (p.suffix == ".pyc" and p.parent.name == "__pycache__")
    }
    if actual != set(manifest["files"]) | {"manifest.json"}:
        raise ValueError("Bundle file inventory differs")
    for name, expected in manifest["files"].items():
        if digest(member(root, name)) != expected:
            raise ValueError("Bundle file differs: " + name)
    if (
        not REVIEWED_SOURCES | {"scripts/v13_train_paired.py"}
        <= manifest["files"].keys()
    ):
        raise ValueError("Incomplete execution source inventory")
    runtime = read_json(member(root, manifest["readiness_config"]))
    configs = {}
    plans = {}
    for arm, (render, reduction) in ARMS.items():
        spec = manifest["arms"][arm]
        config = read_json(member(root, spec["configuration"]))
        verify_configuration(config, runtime)
        plan = restore_plan(read_json(member(root, spec["plan"])))
        configs[arm], plans[arm] = config, plan
        pins = dict(plan.pins)
        if (
            plan.sha256 != spec["plan_sha256"]
            or value_sha(config) != spec["configuration_sha256"]
            or pins["configuration"] != value_sha(config)
            or pins["code"] != value_sha(config["source_sha256"])
            or pins["render"]
            != config["source_sha256"]["src/lifemate/prompt_render.py"]
            or pins["data"] != config["data"]["sha256"]
            or digest(member(root, spec["data"])) != pins["data"]
        ):
            raise ValueError("Configuration, plan or data binding differs")
        if (
            (plan.epochs, plan.accumulation, plan.seed, plan.peak_lr, plan.total_groups)
            != (1, 8, 2026, 1e-4, 307)
            or (config["training_demo_policy"], config["loss_reduction"])
            != (render, reduction)
            or config["data"]["rows"] != 2450
            or config["data"]["sources"] != 803
            or config["data"]["targets"] != 65981
            or config["context_limit"] != 16384
            or config["observer"]["checkpoints"] != [0, 307]
            or config["observer"]["resume_allowed"] is not False
        ):
            raise ValueError("Frozen experiment contract differs")
        for name, expected in config["source_sha256"].items():
            if manifest["files"].get(name) != expected:
                raise ValueError("Reviewed plan source differs: " + name)
    reference = configs["e5-sequence"]
    for arm in ["mmr-sequence", "e5-token"]:
        ignored = (
            {"training_demo_policy", "data"}
            if arm == "mmr-sequence"
            else {"loss_reduction"}
        )
        if {k: v for k, v in reference.items() if k not in ignored} != {
            k: v for k, v in configs[arm].items() if k not in ignored
        } or (plans[arm].example_ids, plans[arm].source_ids, plans[arm].orders) != (
            plans["e5-sequence"].example_ids,
            plans["e5-sequence"].source_ids,
            plans["e5-sequence"].orders,
        ):
            raise ValueError("More than the single preregistered variable differs")
    if manifest["shared_control"] != {
        "T-014": manifest["arms"]["e5-sequence"],
        "T-027": manifest["arms"]["e5-sequence"],
    }:
        raise ValueError("Prospective shared control differs")
    return manifest


def require_approval(approval, manifest_sha, arm):
    if not (
        approval.get("approved_by") == "ARCH"
        and approval.get("scope") == "paired-original-train-execution"
        and approval.get("manifest_sha256") == manifest_sha
        and approval.get("launch_approved") is True
        and approval.get("target_route_approved") is True
        and approval.get("numerical_readiness_passed") is True
        and arm in approval.get("arms", [])
    ):
        raise ValueError(
            "Exact launch, TRAIN-target route and numerical approval required"
        )


def prepare_examples(rows, tokenizer, config, plan, eligible, journal):
    """Retokenize every complete row and require the independent parity hashes."""
    if [r["id"] for r in rows] != list(plan.example_ids) or [
        r["source_id"] for r in rows
    ] != list(plan.source_ids):
        raise ValueError("Ordered data membership differs from plan")
    if (
        len(rows) != config["data"]["rows"]
        or len({r["source_id"] for r in rows}) != config["data"]["sources"]
        or sum(r["completion_tokens"] for r in rows) != config["data"]["targets"]
    ):
        raise ValueError("Source, row or target coverage differs")
    proofs = {}
    for row in journal:
        if row["arm"] == config["training_demo_policy"]:
            if row["id"] in proofs:
                raise ValueError("Duplicate token parity proof")
            proofs[row["id"]] = row
    if set(proofs) != set(plan.example_ids):
        raise ValueError("Incomplete independent token parity proof")
    dataset = RawCompletionDataset(rows, tokenizer, eligible, config["context_limit"])
    if dataset.dropped_long or len(dataset) != len(rows):
        raise ValueError("Dropping or truncating pairs is forbidden")
    examples = []
    for row in rows:
        tokens, offset = dataset.process(row)
        proof = proofs[row["id"]]
        actual = {
            "prompt_sha256": hashlib.sha256(row["prompt"].encode()).hexdigest(),
            "completion_sha256": hashlib.sha256(row["completion"].encode()).hexdigest(),
            "tokens_sha256": value_sha(tokens),
            "prompt_ids_sha256": value_sha(tokens[:offset]),
            "completion_ids_sha256": value_sha(tokens[offset:]),
            "offset": offset,
            "length": len(tokens),
        }
        if any(proof[k] != v for k, v in actual.items()):
            raise ValueError("Complete token identity or loss boundary differs")
        if row["source_id"] in proof["demonstration_sources"] or not set(
            proof["demonstration_sources"]
        ) <= set(eligible):
            raise ValueError("Self-source or excluded-source demonstration")
        examples.append((tokens, offset))
    return examples


def preflight(root, manifest, arm, model_path):
    from transformers import AutoTokenizer

    spec = manifest["arms"][arm]
    config = read_json(member(root, spec["configuration"]))
    plan = restore_plan(read_json(member(root, spec["plan"])))
    vocabulary, special = canonical_tokenizer(model_path, config["model_files"])
    tokenizer = AutoTokenizer.from_pretrained(
        model_path, local_files_only=True, trust_remote_code=False
    )
    if tokenizer.get_vocab() != vocabulary or not set(tokenizer.all_special_ids) <= set(
        special
    ):
        raise ValueError("Tokenizer vocabulary or special declarations differ")
    rows = [json.loads(s) for s in member(root, spec["data"]).read_text().splitlines()]
    journal = [
        json.loads(s)
        for s in member(root, manifest["parity_journal"]).read_text().splitlines()
    ]
    eligible = read_json(member(root, manifest["eligible_sources"]))["ids"]
    examples = prepare_examples(rows, tokenizer, config, plan, eligible, journal)
    return config, plan, examples


def execute_training(config, plan, examples, model_path, output, provenance):
    """Integration seam: tests substitute the loader/observer, never foundation weights."""
    import torch
    from strict_training_observer import train_strict
    from v13_cuda_readiness import (
        capture_initial,
        frozen_fingerprint,
        load_foundation,
        tensor_sha,
    )

    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    terminal = {"valid": False, "quality_claim": False, "provenance": provenance}
    try:
        model, runtime = load_foundation(model_path, config)
        initial = {
            n: tensor_sha(p) for n, p in model.named_parameters() if p.requires_grad
        }
        initialization = capture_initial(model)
        rng = {
            "python": value_sha(initialization["python_rng"]),
            "torch": tensor_sha(initialization["torch_rng"]),
            "cuda": [tensor_sha(value) for value in initialization["cuda_rng"]],
        }
        atomic_write(output / "runtime.json", runtime)
        atomic_write(
            output / "initial-adapter.json",
            {"tensors": initial, "sha256": value_sha(initial)},
        )
        atomic_write(output / "initial-rng.json", rng)
        atomic_write(output / "initial-frozen.json", frozen_fingerprint(model))
        result = train_strict(
            model,
            examples,
            plan,
            output=output / "training",
            provenance=provenance,
            loss_reduction=config["loss_reduction"],
            device="cuda:0",
            dtype=torch.float16,
        )
        if (
            not result["audit"]["valid"]
            or result["audit"]["applied"] != plan.total_groups
        ):
            raise ValueError("Incomplete strict final checkpoint")
        model.save_pretrained(output / "final-adapter", safe_serialization=True)
        files = {
            str(p.relative_to(output)): digest(p)
            for p in (output / "final-adapter").rglob("*")
            if p.is_file()
        }
        if not files or not any(name.endswith(".safetensors") for name in files):
            raise ValueError("Final adapter export is incomplete")
        terminal.update(
            valid=True,
            final_attempt=plan.total_groups,
            files=files,
            audit=result["audit"],
        )
    except Exception as exc:
        terminal["error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        atomic_write(output / "terminal.json", terminal)
    return terminal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--manifest-sha", required=True)
    parser.add_argument("--arm", required=True, choices=ARMS)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--approval", type=Path)
    args = parser.parse_args()
    manifest = verify_bundle(args.bundle, args.manifest_sha)
    if (
        Path(__file__).resolve()
        != (args.bundle / "scripts/v13_train_paired.py").resolve()
    ):
        raise ValueError("Execute only the frozen bundle entry point")
    for name, module in list(sys.modules.items()):
        source = "scripts/" + name + ".py"
        if (
            source in manifest["files"]
            and Path(module.__file__).resolve() != member(args.bundle, source).resolve()
        ):
            raise ValueError("Imported source escaped frozen bundle: " + name)
    if args.output.exists():
        raise FileExistsError(args.output)
    if not args.preflight_only:
        require_approval(
            read_json(args.approval) if args.approval else {},
            args.manifest_sha,
            args.arm,
        )
    config, plan, examples = preflight(args.bundle, manifest, args.arm, args.model)
    provenance = {
        "manifest_sha256": args.manifest_sha,
        "arm": args.arm,
        "plan_sha256": plan.sha256,
    }
    if args.preflight_only:
        args.output.mkdir(parents=True, exist_ok=False)
        atomic_write(
            args.output / "preflight.json",
            {
                **provenance,
                "rows": len(examples),
                "targets": sum(len(t) - o for t, o in examples),
                "model_loaded": False,
            },
        )
    else:
        execute_training(config, plan, examples, args.model, args.output, provenance)


if __name__ == "__main__":
    main()

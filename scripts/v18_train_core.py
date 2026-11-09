"""Bounded v18.1 T1 pilot with protected adapter and optimizer checkpoints."""

from __future__ import annotations


def checkpoint_steps(planned_updates):
    if type(planned_updates) is not int or planned_updates < 1:
        raise ValueError("Checkpoint planning needs a positive integer budget")
    return sorted({(planned_updates * p + 99) // 100 for p in (50, 75, 100, 125)})


def checkpoint_due(config, progress, *, skipped=False):
    policy = config["checkpoint_policy"]
    return (
        not skipped
        and progress["optimizer_updates"] in checkpoint_steps(policy["planned_updates"])
    ) or (
        int(progress["training_seconds"] // policy["wall_seconds"])
        > int(progress["last_checkpoint_seconds"] // policy["wall_seconds"])
    )


def validate_config(config):
    expected = {
        "recipe": "v18-T1",
        "id": "T1-pilot",
        "epochs": 1,
        "optimizer_updates": 75,
        "max_seq_length": 16384,
        "num_layers": 16,
        "expected_modules": 124,
        "expected_adapter_parameters": 16232448,
        "base_quantization": "nf4",
        "bitsandbytes_version": "0.50.2",
        "cuda_placement": "two-gpu-layer-split",
        "retrieval": "mmr_quota",
        "accumulation": 8,
        "learning_rate": 1e-4,
        "warmup_ratio": 0.05,
        "seed": 2026,
        "expected_base_parameters": 4539265536,
    }
    if any(config.get(key) != value for key, value in expected.items()):
        raise ValueError("Configuration differs from the bounded T1 pilot recipe")
    policy = config.get("checkpoint_policy")
    if (
        policy
        != {
            "planned_updates": 60,
            "percentages": [50, 75, 100, 125],
            "wall_seconds": 43200,
            "retain_all": True,
        }
        or policy.get("retain_all") is not True
    ):
        raise ValueError("T1 pilot requires the complete v18.1 checkpoint policy")
    if any(
        config["lora"].get(k) != v
        for k, v in {"rank": 16, "alpha": 32, "dropout": 0.05}.items()
    ):
        raise ValueError("T1 must retain the main200 LoRA layer recipe")
    train, heldout = config["allowed_sources"], config["heldout_sources"]
    if (
        len(train) != 588
        or len(heldout) != 323
        or len(set(train)) != len(train)
        or len(set(heldout)) != len(heldout)
        or set(train) & set(heldout)
        or config["expected_pairs"] < config["optimizer_updates"] * 8
        or len(set(config["holdout_apps"])) != 6
    ):
        raise ValueError("T1 split or single-pass optimizer budget changed")

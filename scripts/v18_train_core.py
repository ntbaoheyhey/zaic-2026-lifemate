"""Strict fixed-step T1 recipe; no heldout-loss selection or extra epochs."""

from __future__ import annotations


def validate_config(config):
    expected = {
        "recipe": "v18-T1",
        "id": "T1",
        "epochs": 1,
        "optimizer_updates": 200,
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
        raise ValueError("Configuration differs from the fixed T1 recipe")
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
        or config["expected_pairs"] < 200 * 8
        or len(set(config["holdout_apps"])) != 6
    ):
        raise ValueError("T1 split or single-pass optimizer budget changed")

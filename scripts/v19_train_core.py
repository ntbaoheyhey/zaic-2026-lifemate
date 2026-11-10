"""Bounded R2 contracts for whole gold and verified synthetic trajectories."""

from __future__ import annotations

import math
from collections import Counter, defaultdict


def validate_config(config):
    expected = {
        "recipe": "v19-R2",
        "epochs": 1,
        "max_seq_length": 16384,
        "num_layers": 32,
        "expected_modules": 248,
        "expected_adapter_parameters": 129859584,
        "expected_base_parameters": 4539265536,
        "base_quantization": "nf4",
        "bitsandbytes_version": "0.50.2",
        "cuda_placement": "two-gpu-layer-split",
        "retrieval": "none",
        "accumulation": 8,
        "learning_rate": 2e-4,
        "warmup_ratio": 0.03,
        "seed": 2026,
        "source_balance": "equal-groups-parents-variants",
        "wall_budget_seconds": 14400,
        "training_budget_seconds": 10800,
        "save_reserve_seconds": 300,
    }
    if any(config.get(key) != value for key, value in expected.items()):
        raise ValueError("Configuration differs from the bounded v19 R2 recipe")
    if any(
        config["lora"].get(k) != v
        for k, v in {"rank": 64, "alpha": 128, "dropout": 0.05}.items()
    ):
        raise ValueError("R2 requires all-layer rank64 LoRA")
    size = config["expected_pairs"]
    if (
        type(size) is not int
        or size < 2
        or config["optimizer_updates"] != math.ceil(size / 8)
        or not 1 <= config["optimizer_updates"] <= 100
    ):
        raise ValueError("R2 needs a bounded single-pass complete-source census")
    policy = config["checkpoint_policy"]
    if policy != {
        "planned_updates": config["optimizer_updates"],
        "percentages": [50, 75, 100, 125],
        "wall_seconds": 43200,
        "retain_all": True,
    }:
        raise ValueError("R2 requires retained checkpoints")
    sources = config["sources"]
    allowed, heldout = config["allowed_sources"], config["heldout_sources"]
    eligible = config["eligible_train_sources"]
    families = set(config["heldout_families"])
    if (
        not families
        or len(allowed) != len(set(allowed))
        or len(heldout) != len(set(heldout))
        or len(eligible) != len(set(eligible))
        or set(eligible) & set(heldout)
        or set(allowed) != set(sources)
        or set(allowed) & set(heldout)
    ):
        raise ValueError("R2 source partition is incomplete or contaminated")
    for sid, source in sources.items():
        parent, group = source["parent_id"], source["group"]
        if parent in heldout or source["purpose"] != "train":
            raise ValueError("Heldout source or parent cannot enter R2")
        if group == "gold":
            if parent not in eligible or source["input_mode"] not in {
                "gold",
                "train_augmentation",
            }:
                raise ValueError("Gold ancestry must be in frozen train eligibility")
        elif group == "synthetic":
            if (
                parent in eligible
                or sid in eligible
                or source["input_mode"] != "verified_synthetic"
                or source.get("verified") is not True
                or not source["template_families"]
                or families & set(source["template_families"])
            ):
                raise ValueError("Synthetic verification or family exclusion failed")
        else:
            raise ValueError("Unknown R2 source group")
        if (
            type(source["decisions"]) is not int
            or source["decisions"] < 1
            or type(source["ends_in_ask"]) is not bool
        ):
            raise ValueError("Source must declare its complete decision count")
    if {s["group"] for s in sources.values()} != {"gold", "synthetic"}:
        raise ValueError("R2 requires both gold and synthetic sources")
    if sum(s["decisions"] for s in sources.values()) != size:
        raise ValueError("Source census differs from the optimizer budget")


def validate_rows(rows, config):
    validate_config(config)
    if len(rows) != config["expected_pairs"] or len({r["id"] for r in rows}) != len(
        rows
    ):
        raise ValueError("Missing or duplicate native decisions")
    grouped = defaultdict(list)
    for row in rows:
        if set(row) & {"label", "initial_state", "final_state", "state_hash"}:
            raise ValueError("Verifier-only state cannot be training input")
        if row["source_id"] not in config["sources"]:
            raise ValueError("Unregistered source")
        source = config["sources"][row["source_id"]]
        if (
            row["controller"] != "native"
            or row["input_mode"] != source["input_mode"]
            or not 0 < row["prompt_tokens"] < row["total_tokens"] <= 16384
            or row["prompt_tokens"] + row["completion_tokens"] != row["total_tokens"]
            or row["prompt_tokens"] + 256 > 16384
            or not 0 < row["completion_tokens"] <= 256
            or not row["completion"].endswith("<|im_end|>")
            or row["completion"].count("<|im_end|>") != 1
            or type(row["step"]) is not int
            or type(row["terminal"]) is not bool
            or row["terminal"] != (row["completion"] == "<|im_end|>")
        ):
            raise ValueError("Invalid complete native response-only sequence")
        grouped[row["source_id"]].append(row)
    if set(grouped) != set(config["sources"]):
        raise ValueError("Missing complete source")
    for sid, group in grouped.items():
        source = config["sources"][sid]
        ordered = sorted(group, key=lambda r: r["step"])
        if (
            [r["step"] for r in ordered] != list(range(source["decisions"]))
            or any(r["terminal"] for r in ordered[:-1])
            or ordered[-1]["terminal"] == source["ends_in_ask"]
        ):
            raise ValueError("Partial trajectory or premature terminal decision")


def source_weights(rows, config):
    """Equal group, parent and variant mass; every native decision is retained."""
    validate_rows(rows, config)
    sources = config["sources"]
    parents = defaultdict(set)
    variants = Counter()
    for source in sources.values():
        group, parent = source["group"], source["parent_id"]
        parents[group].add(parent)
        variants[group, parent] += 1
    weights = []
    for row in rows:
        source = sources[row["source_id"]]
        group, parent = source["group"], source["parent_id"]
        weights.append(
            len(rows)
            / (
                len(parents)
                * len(parents[group])
                * variants[group, parent]
                * source["decisions"]
            )
        )
    return weights


def training_deadline(config, invocation_started, training_started, seconds):
    if not 60 <= seconds <= config["training_budget_seconds"]:
        raise ValueError("R2 training cap must leave setup and checkpoint time")
    return min(
        training_started + seconds,
        invocation_started
        + config["wall_budget_seconds"]
        - config["save_reserve_seconds"],
    )


def validate_completion(record, config):
    """Require the exact, complete single pass before any R2 evaluation."""
    validate_config(config)
    progress = record.get("progress", {})
    if (
        record.get("provenance", {}).get("config") != config
        or record.get("status") != "epoch-complete"
        or progress.get("epoch") != 1
        or progress.get("cursor") != 0
        or progress.get("optimizer_updates") != config["optimizer_updates"]
        or progress.get("attempts") != config["optimizer_updates"]
    ):
        raise ValueError("R2 requires one complete pass with no skipped updates")

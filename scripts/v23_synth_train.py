"""Freeze F4syn's data phase while retaining the F4 optimizer and cosine progress."""

from __future__ import annotations

import copy
import math

from v22_training import fingerprint


def mixed_arm(parent_arm, pool_sizes, synth_rows):
    """Keep the parent epoch size and REPLAY share, sampling SYNTH at most 30%."""
    if synth_rows < 1 or not parent_arm["final_all_data"]:
        raise ValueError("F4syn requires an accepted SYNTH pool and the F4 ship arm")
    counts = {
        name: pool_sizes[name] if count == "all" else count
        for name, count in parent_arm["datasets"].items()
    }
    if set(counts) != {"GOLD_ALL", "NOISY_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED"}:
        raise ValueError("Require the original four F4 pools")
    total = sum(counts.values())
    synth = min(synth_rows, math.floor(total * 0.3))
    natural = counts["GOLD_ALL"] + counts["NOISY_ALL"]
    if synth < 1 or synth >= natural:
        raise ValueError("Insufficient F4 natural rows for the synthetic mixture")
    remaining = natural - synth
    gold = round(remaining * counts["GOLD_ALL"] / natural)
    arm = copy.deepcopy(parent_arm)
    arm["datasets"] = {
        **counts,
        "GOLD_ALL": gold,
        "NOISY_ALL": remaining - gold,
        "SYNTH": synth,
    }
    return arm


def configure_synth(config, pool_sizes, pins, position, batches):
    """Create an explicit sibling data phase; the F4 segment-two config is untouched."""
    original = copy.deepcopy(config)
    result = copy.deepcopy(config)
    if original.get("noisy_pool_transition") or original.get("synth_pool_transition"):
        raise ValueError("Start F4syn from the original F4 segment-one checkpoint")
    if set(pins) != set(original["pool_pins"]) | {"SYNTH"}:
        raise ValueError("Require exactly the F4 pools plus SYNTH")
    for name in ("GOLD_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED"):
        if pins[name] != original["pool_pins"][name]:
            raise ValueError("Gold and REPLAY pool bytes must remain unchanged")
    result["arm"] = mixed_arm(original["arm"], pool_sizes, pool_sizes["SYNTH"])
    result.update(
        arm_name="F4syn",
        pool_pins=copy.deepcopy(pins),
        checkpoint_interval=720,
        checkpoint_source_offset=position["sources_seen"],
        public_checkpoint_sources=[position["sources_seen"] + 1440],
        synth_batch_snapshot=copy.deepcopy(batches),
    )
    result.pop("epoch_order_override", None)
    result["synth_pool_transition"] = {
        "from_arm": original["arm"],
        "from_pool_pins": original["pool_pins"],
        "from_fingerprint": fingerprint(original["arm"], original["pool_pins"]),
        "to_fingerprint": fingerprint(result["arm"], pins),
        "from_position": copy.deepcopy(position),
        # Epoch/cursor now describe the newly frozen mixture, not the old stream.
        # Cumulative sources and optimizer attempts keep their parent values.
        "to_position": {
            "epoch": 0,
            "cursor": 0,
            "sources_seen": position["sources_seen"],
        },
        "planned_updates": original["planned_updates"],
    }
    return result


def resume_synth_state(config, saved):
    transition = config["synth_pool_transition"]
    expected = fingerprint(config["arm"], config["pool_pins"])
    source_arm = transition["from_arm"]
    if (
        transition["from_fingerprint"]
        != fingerprint(source_arm, transition["from_pool_pins"])
        or transition["to_fingerprint"] != expected
        or saved["fingerprint"] != transition["from_fingerprint"]
        or {key: saved[key] for key in ("epoch", "cursor", "sources_seen")}
        != transition["from_position"]
        or config["planned_updates"] != transition["planned_updates"]
        or {k: v for k, v in source_arm.items() if k != "datasets"}
        != {k: v for k, v in config["arm"].items() if k != "datasets"}
        or transition["to_position"]
        != {"epoch": 0, "cursor": 0, "sources_seen": saved["sources_seen"]}
    ):
        raise ValueError("F4syn must retain its exact parent and optimizer schedule")
    return {**saved, **transition["to_position"], "fingerprint": expected}

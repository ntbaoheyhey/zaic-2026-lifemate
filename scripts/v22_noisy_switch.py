"""Switch unstarted v22 segments to new train-only noisy views without replaying progress."""

from __future__ import annotations

import base64
import copy
import json
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_data import validate_sources
from v22_jobs import digest
from v22_training import fingerprint, training_epoch_rows


def refresh_noisy_pools(
    plan, replacements, shared_inputs=None, *, provenance=None, seed=None
):
    """Replace noise, retaining recipe, clean/replay data and optimizer schedule."""
    if set(replacements) - {"NOISY_DEV", "NOISY_ALL"}:
        raise ValueError("Only noisy pools may change at this segment boundary")
    shared = bool(plan.get("external_assets"))
    if shared and shared_inputs is None:
        raise ValueError("Provide pinned shared inputs for a noise switch")
    result = expand_assets(copy.deepcopy(plan), shared_inputs)
    config = result["config"]
    old_config = copy.deepcopy(config)
    if seed is not None:
        if type(seed) is not int:
            raise ValueError("The declared training seed must be an integer")
        config["arm"]["seed"] = seed
    old_pools = {
        name: [
            json.loads(line)
            for line in base64.b64decode(result["files"][path]).splitlines()
        ]
        for name, path in config["pools"].items()
    }
    pools = copy.deepcopy(old_pools)
    changed = []
    for name, payload in replacements.items():
        if name not in config["arm"]["datasets"]:
            continue
        pin = digest(payload)
        if pin == config["pool_pins"][name]:
            continue
        rows = [json.loads(line) for line in payload.splitlines()]
        validate_sources(
            rows,
            config["excluded_ancestry"],
            final_all_data=config["arm"]["final_all_data"],
        )
        if len({row["id"] for row in rows}) != len(rows):
            raise ValueError("Noisy source IDs must remain unique")
        old_parents = {row["id"]: row.get("parent_id") for row in old_pools[name]}
        if any(
            row["id"] in old_parents and old_parents[row["id"]] != row.get("parent_id")
            for row in rows
        ):
            raise ValueError("A noisy source cannot change its ancestry")
        pools[name] = rows
        path = config["pools"][name]
        result["files"][path] = base64.b64encode(payload).decode()
        result["pins"][path] = config["pool_pins"][name] = pin
        changed.append(name)
    if not changed and config["arm"] == old_config["arm"]:
        return copy.deepcopy(plan)
    config["noisy_pool_provenance"] = copy.deepcopy(provenance or {})
    if result.get("resume"):
        before = copy.deepcopy(result["resume"]["next_position"])
        old_rows = training_epoch_rows(old_config, old_pools, before["epoch"])
        if not 0 <= before["cursor"] <= len(old_rows):
            raise ValueError("Parent source cursor is outside its pinned epoch")
        # The old permutation records which sources were already trained. Preserve
        # its remaining order; newly nonempty views join the unconsumed suffix.
        config.pop("epoch_order_override", None)
        new_rows = training_epoch_rows(config, pools, before["epoch"])
        key = lambda row: (row["dataset"], row["id"])
        old_keys, new_keys = list(map(key, old_rows)), list(map(key, new_rows))
        new_set, old_set = set(new_keys), set(old_keys)
        prefix = [k for k in old_keys[: before["cursor"]] if k in new_set]
        suffix = [k for k in old_keys[before["cursor"] :] if k in new_set]
        suffix.extend(k for k in new_keys if k not in old_set)
        if len(prefix + suffix) != len(new_keys) or set(prefix + suffix) != new_set:
            raise ValueError("Noise switch would repeat or omit an epoch source")
        after = {**before, "cursor": len(prefix)}
        config["epoch_order_override"] = {
            "epoch": before["epoch"],
            "keys": [list(k) for k in prefix + suffix],
        }
        config["noisy_pool_transition"] = {
            "from_fingerprint": fingerprint(old_config["arm"], old_config["pool_pins"]),
            "to_fingerprint": fingerprint(config["arm"], config["pool_pins"]),
            "from_arm": old_config["arm"],
            "from_pool_pins": old_config["pool_pins"],
            "from_position": before,
            "to_position": after,
            "changed_pools": changed,
            "removed_empty_views": len(old_set - new_set),
            "added_nonempty_views": len(new_set - old_set),
            "optimizer_rng_updates_and_schedule_preserved": True,
        }
    # Old sealed segments predate the declared transition path. Update only the
    # runtime files needed to consume it; all other code and the parent stay pinned.
    for name in ("v22_training.py", "v22_resume.py"):
        path = "scripts/" + name
        payload = Path(__file__).with_name(name).read_bytes()
        result["files"][path] = base64.b64encode(payload).decode()
        result["pins"][path] = digest(payload)
    return externalize(result, shared_inputs) if shared else result


def replacements_from_manifest(repo, manifest, arm):
    replacements = {}
    for name in arm["datasets"]:
        if name not in {"NOISY_DEV", "NOISY_ALL"}:
            continue
        record = manifest["pools"][name]
        payload = (Path(repo) / record["training"]).read_bytes()
        if digest(payload) != record["training_sha256"]:
            raise ValueError("Noisy dataset differs from its published pin")
        replacements[name] = payload
    return replacements

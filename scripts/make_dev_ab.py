"""Deterministic dev-A/dev-B allocation; original manifest stays immutable."""

import argparse
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


def category(row):
    calls = row["label"]["tool_calls"]
    return (
        "empty"
        if not calls
        else "ask"
        if any(c["name"] == "sys.ask_missing_info" for c in calls)
        else "action"
    )


def build_dev_ab(manifest, rows, b_count=80, protected_count=75, seed=2026):
    dev = manifest["partitions"]["dev"]
    if len(dev) != len(set(dev)) or not 0 <= protected_count <= len(dev):
        raise ValueError("Invalid original dev IDs or protected prefix")
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows) or not set(dev) <= by_id.keys():
        raise ValueError("Duplicate or missing dataset IDs")
    eligible = dev[protected_count:]
    if not 0 < b_count <= len(eligible):
        raise ValueError("dev-B does not fit outside protected prefix")
    strata = defaultdict(list)
    for ident in eligible:
        strata[category(by_id[ident])].append(ident)
    quotas = {k: len(ids) * b_count // len(eligible) for k, ids in strata.items()}
    remainder = b_count - sum(quotas.values())
    priority = sorted(
        strata, key=lambda k: (-(len(strata[k]) * b_count % len(eligible)), k)
    )
    for k in priority[:remainder]:
        quotas[k] += 1
    selected = set()
    for k, identifiers in strata.items():
        ordered = sorted(
            identifiers,
            key=lambda ident: hashlib.sha256(
                f"devB:{seed}:{ident}".encode()
            ).hexdigest(),
        )
        selected.update(ordered[: quotas[k]])
    parts = {
        "dev-A": [i for i in dev if i not in selected],
        "dev-B": [i for i in dev if i in selected],
    }
    return {
        "version": 1,
        "source_split": "train",
        "seed": seed,
        "dataset_sha256": manifest["dataset_sha256"],
        "method": "protect first 75 previously inspected dev IDs; proportional largest-remainder empty/ask/action allocation, sha256 devB:seed:id ranking",
        "protected_prefix_count": protected_count,
        "dev_b_strata": quotas,
        "counts": {k: len(v) for k, v in parts.items()},
        "partitions": parts,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    p.add_argument("--manifest", default="outputs/splits.json")
    p.add_argument("--output", default="outputs/dev-ab.json")
    args = p.parse_args()
    original = Path(args.manifest).read_bytes()
    manifest = json.loads(original)
    data = Path(args.root) / "train/train.jsonl"
    if hashlib.sha256(data.read_bytes()).hexdigest() != manifest["dataset_sha256"]:
        raise ValueError("Dataset/manifest mismatch")
    result = build_dev_ab(manifest, read_jsonl(data))
    result["source_manifest_sha256"] = hashlib.sha256(original).hexdigest()
    output = Path(args.output)
    if output.exists():
        if json.loads(output.read_text()) != result:
            raise ValueError("Existing dev split differs; refusing overwrite")
    else:
        atomic_json(output, result)
    assert Path(args.manifest).read_bytes() == original
    print(
        json.dumps(
            {
                "output": str(output),
                "counts": result["counts"],
                "dev_b_strata": result["dev_b_strata"],
            }
        )
    )


if __name__ == "__main__":
    main()

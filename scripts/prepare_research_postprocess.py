"""Learn opt-in rule associations/thresholds exclusively outside heldout-agent150."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from cuda_latency import digest
from research_postprocess import closest_name, folded, values_at

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def prepare(root, output):
    if output.exists():
        raise ValueError("Freeze rules before heldout, never overwrite them")
    heldout_path = Path("outputs/v8-r-agent-heldout-150-01/manifest.json")
    heldout = json.loads(heldout_path.read_text())
    original = json.loads(Path("outputs/splits.json").read_text())
    if digest(root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Original dataset differs")
    ids = set(original["partitions"]["train"]) - set(heldout["ids"])
    rows = [r for r in read_jsonl(root / "train/train.jsonl") if r["id"] in ids]
    audit = json.loads(Path("research/lifemate/v8-r34-train-audit.json").read_text())
    if (
        audit["samples"] != len(rows)
        or audit["heldout_ids_sha256"] != heldout["ids_sha256"]
    ):
        raise ValueError("Train structure audit selection differs")
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    entity_rules = []
    for item in audit["argument_candidates"]:
        if item["support"] < 20 or item["schema_match"] == "fuzzy":
            continue
        for path, count in item["paths"].items():
            if (
                path.split("/")[-1] in {"name", "title", "room", "location", "artist"}
                and count / item["support"] >= 0.8
            ):
                entity_rules.append(
                    {
                        "tool": item["tool"],
                        "argument": item["argument"],
                        "path": path,
                        "support": item["support"],
                        "path_matches": count,
                    }
                )
    calibration = []
    write_counts, preceding_empty = Counter(), Counter()
    for row in rows:
        env = runtime.ToolEnv("train", row["id"], root=root)
        initial, seen = env.get_state(), defaultdict(list)
        for call in row["label"]["tool_calls"]:
            tool = catalog.get(call["name"], {})
            if tool.get("kind") == "write":
                write_counts[call["name"]] += 1
                for name, args in seen.items():
                    if any(a == {} for a in args):
                        preceding_empty[call["name"], name] += 1
            if tool.get("kind") == "read":
                seen[call["name"]].append(call.get("arguments", {}))
            for rule in entity_rules:
                if rule["tool"] != call["name"]:
                    continue
                value = call.get("arguments", {}).get(rule["argument"])
                if not isinstance(value, str):
                    continue
                names = values_at(initial.get(tool["app"], {}), rule["path"].split("/"))
                # Clean labels must stay unchanged, including queries not in env.
                calibration.append((value, value, names, "clean"))
                if value not in names:
                    continue
                variants = {folded(value)}
                if len(value) >= 6:
                    variants.add(value[:-1])
                    middle = len(value) // 2
                    variants.add(
                        value[:middle]
                        + value[middle + 1]
                        + value[middle]
                        + value[middle + 2 :]
                    )
                calibration.extend(
                    (v, value, names, "synthetic") for v in variants if v != value
                )
    measurements = []
    for max_distance in (0, 1, 2):
        for min_ratio in (0.85, 0.9, 0.95):
            for min_margin in (0.1, 0.2):
                matching = {
                    "max_distance": max_distance,
                    "min_ratio": min_ratio,
                    "min_margin": min_margin,
                }
                counts = Counter()
                for value, expected, names, kind in calibration:
                    fixed = closest_name(value, names, **matching)
                    counts[kind + "_samples"] += 1
                    counts[kind + "_correct"] += fixed == expected
                    counts[kind + "_wrong_change"] += (
                        fixed != value and fixed != expected
                    )
                measurements.append({"matching": matching, **counts})
    safe = [
        m
        for m in measurements
        if not m["clean_wrong_change"] and not m["synthetic_wrong_change"]
    ]
    if not safe:
        raise ValueError("No threshold avoids train corruption; do not enable names")
    chosen = max(
        safe,
        key=lambda m: (
            m["synthetic_correct"],
            -m["matching"]["max_distance"],
            m["matching"]["min_ratio"],
            m["matching"]["min_margin"],
        ),
    )
    reads = []
    for (write, read), count in sorted(preceding_empty.items()):
        support = write_counts[write]
        schema = catalog[read]["parameters"]
        if support >= 20 and count / support >= 0.9 and not schema.get("required"):
            reads.append(
                {
                    "write": write,
                    "read": read,
                    "write_support": support,
                    "preceded_by_empty_read": count,
                    "probability": count / support,
                }
            )
    record = {
        "partition": "original-train-excluding-heldout-agent",
        "samples": len(rows),
        "selection_sha256": hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest(),
        "dataset_sha256": original["dataset_sha256"],
        "heldout_manifest_sha256": digest(heldout_path),
        "source_sha256": digest(__file__),
        "enabled_by_default": False,
        "entity_arguments": entity_rules,
        "matching": chosen["matching"],
        "reads_before_write": reads,
        "calibration": chosen,
        "calibration_scope": "Clean train arguments plus deterministic synthetic text perturbations. This is threshold calibration, not heldout accuracy or ASR evidence.",
        "evaluation_required": "Replay both single-factor transformations on frozen heldout predictions; measure exact calls/F1/state and keep timeout outcomes. Never infer quality from calibration.",
    }
    atomic_json(output, record)
    return record


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("data"))
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(prepare(a.root, a.output), ensure_ascii=False))

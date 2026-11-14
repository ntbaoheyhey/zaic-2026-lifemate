"""Train-only aggregates and ToolEnv probes on C's program-invented fixtures."""

from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from lifemate.tool_cards import schema_sha256


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def train_evidence(root, pins):
    catalog = json.loads((root / "train/train_tools_catalog.json").read_text())
    specs = {t["name"]: t for a in catalog["apps"] for t in a["tools"]}
    excluded = set(json.loads(pins.read_text())["heldout_panels"]["A152"])
    counts, optional, preceding, asks, priority = (
        Counter(),
        defaultdict(Counter),
        defaultdict(Counter),
        defaultdict(Counter),
        Counter(),
    )
    included = []
    formats = defaultdict(lambda: defaultdict(Counter))
    wording = defaultdict(lambda: defaultdict(Counter))
    wording_present = defaultdict(lambda: defaultdict(Counter))
    for line in (root / "train/train.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["id"] in excluded:
            # Dev labels select app coverage order only; never mine their wording
            # or argument conventions for the cards.
            priority.update(c["name"].split(".")[0] for c in row["label"]["tool_calls"])
            continue
        if not row["id"].startswith("train_"):
            raise ValueError("Only train sources may enter card statistics")
        included.append(row["id"])
        words = re.findall(r"\w+", row.get("audio_text", "").lower())
        cues = set(words) | {" ".join(pair) for pair in itertools.pairwise(words)}
        reads = set()
        for call in row["label"]["tool_calls"]:
            name, args = call["name"], call["arguments"]
            counts[name] += 1
            schema = specs[name]["parameters"]
            optional[name].update(
                k for k in args if k not in schema.get("required", [])
            )
            for key, value in args.items():
                shape = type(value).__name__
                if isinstance(value, str):
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                        shape = "YYYY-MM-DD"
                    elif re.fullmatch(
                        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}", value
                    ):
                        shape = "ISO-8601-seconds-offset"
                    elif value in schema.get("properties", {}).get(key, {}).get(
                        "enum", []
                    ):
                        shape = "enum:" + value
                formats[name][key][shape] += 1
            for key in schema.get("properties", {}):
                if key not in schema.get("required", []):
                    wording[name][key].update(cues)
                    if key in args:
                        wording_present[name][key].update(cues)
            preceding[name].update(reads)
            if name == "sys.ask_missing_info":
                asks[args["tool_name"]].update(args["params"])
            if specs[name].get("kind") == "read":
                reads.add(name)
    conventions = {}
    for name, n in counts.items():
        if n < 5:
            continue
        conventions[name] = {
            "occurrences": n,
            "preceding_reads_ge90pct": {
                k: v for k, v in preceding[name].items() if v / n >= 0.9
            },
            "optional_presence": {
                k: {"present": optional[name][k], "absent": n - optional[name][k]}
                for k in specs[name]["parameters"].get("properties", {})
                if k not in specs[name]["parameters"].get("required", [])
                and max(optional[name][k], n - optional[name][k]) / n >= 0.9
            },
        }
    return {
        "kind": "train-only-card-statistics",
        "train_sha256": sha(root / "train/train.jsonl"),
        "panel_pin_sha256": sha(pins),
        "excluded_dev_sources": len(excluded),
        "included_sources": len(included),
        "included_ids_sha256": schema_sha256(sorted(included)),
        "priority_apps": priority.most_common(),
        "counts": dict(counts),
        "conventions": conventions,
        "ask_parameters": dict(asks),
        "value_formats": {name: dict(values) for name, values in formats.items()},
        "optional_wording_ge90pct_min5": {
            name: {
                key: {
                    cue: {"occurrences": n, "present": wording_present[name][key][cue]}
                    for cue, n in counts.items()
                    if n >= 5 and wording_present[name][key][cue] / n >= 0.9
                }
                for key, counts in fields.items()
            }
            for name, fields in wording.items()
        },
    }


def fixture_evidence(root, c_scripts):
    sys.path.insert(0, str(c_scripts))
    from v19_program_tasks import blueprints
    from v19_synthetic import load_runtime

    catalog_path = root / "public_test/public_test_tools_catalog.json"
    catalog = json.loads(catalog_path.read_text())
    specs = {t["name"]: t for a in catalog["apps"] for t in a["tools"]}
    tasks = blueprints(catalog)
    runtime = load_runtime(root / "public_test/zaic_tools")
    samples, records = {}, []
    with tempfile.TemporaryDirectory(prefix="v25d-invented-") as folder:
        temporary = Path(folder)
        split = temporary / "public_test"
        split.mkdir()
        (split / "public_test_tools_catalog.json").write_bytes(
            catalog_path.read_bytes()
        )

        def environment(state, key):
            p = split / "public_test_environment" / key / "state.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(state, ensure_ascii=False))
            return runtime.ToolEnv("public_test", key, root=temporary)

        for i, task in enumerate(tasks):
            env = environment(task["initial_state"], f"invented-{i}")
            for call in task["reference_calls"]:
                name, args = call["name"], call["arguments"]
                state = {
                    "_meta": copy.deepcopy(task["initial_state"]["_meta"]),
                    **env.get_state(),
                }
                before = env.get_state_hash()
                valid = env.validate(name, args)
                result = env.call(name, args)
                if not valid["ok"] or not result["ok"]:
                    raise ValueError(
                        "C invented fixture failed schema validation: " + name
                    )
                records.append(
                    {
                        "tool": name,
                        "fixture": task["template_id"],
                        "case": "flow",
                        "arguments": args,
                        "validation": valid,
                        "result": result,
                        "state_changed": before != env.get_state_hash(),
                    }
                )
                samples.setdefault(name, (state, args))
        for name, (state, args) in sorted(samples.items()):
            if name.startswith("sys."):
                continue
            variants = []
            schema = specs[name]["parameters"]
            for key in schema.get("required", []):
                variants.append(
                    ("missing:" + key, {k: v for k, v in args.items() if k != key})
                )
            for key, p in schema.get("properties", {}).items():
                variants.append(("wrong_type:" + key, {**args, key: []}))
                if "enum" in p:
                    variants.append(
                        ("invalid_enum:" + key, {**args, key: "__invalid__"})
                    )
                if "exclusiveMinimum" in p:
                    variants.append(
                        ("boundary:" + key, {**args, key: p["exclusiveMinimum"]})
                    )
                if "x-ref" in p:
                    variants.append(
                        (
                            "unknown_reference:" + key,
                            {**args, key: "__invented_missing_id__"},
                        )
                    )
            for n, (case, values) in enumerate(variants):
                env = environment(state, f"probe-{name}-{n}")
                before = env.get_state_hash()
                valid = env.validate(name, values)
                result = env.call(name, values)
                records.append(
                    {
                        "tool": name,
                        "case": case,
                        "arguments": values,
                        "validation": valid,
                        "result": result,
                        "state_changed": before != env.get_state_hash(),
                    }
                )
    expected = {
        t["name"]
        for a in catalog["apps"]
        if a["id"] in {t["app"] for t in tasks}
        for t in a["tools"]
    }
    if expected - samples.keys():
        raise ValueError("Invented fixtures do not cover every new tool")
    return {
        "kind": "invented-ToolEnv-card-probes",
        "fixture_count": len(tasks),
        "new_tools": len(expected),
        "catalog_sha256": sha(catalog_path),
        "fixture_sources": {
            name: sha(c_scripts / name)
            for name in ["v19_program_tasks.py", "v19_synthetic.py"]
        },
        "tools": sorted(expected),
        "records": records,
        "inputs": "catalogs and C program-invented fixtures only; no competition test sample read",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["train", "fixtures"])
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--pins", type=Path)
    p.add_argument("--c-scripts", type=Path)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh evidence path")
    evidence = (
        train_evidence(args.data_root, args.pins)
        if args.mode == "train"
        else fixture_evidence(args.data_root, args.c_scripts)
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: v
                for k, v in evidence.items()
                if k
                in [
                    "kind",
                    "included_sources",
                    "excluded_dev_sources",
                    "fixture_count",
                    "new_tools",
                ]
            }
        )
    )


if __name__ == "__main__":
    main()

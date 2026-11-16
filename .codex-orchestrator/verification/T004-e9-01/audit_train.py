"""Aggregate original-train ask order/schema audit; no inference or raw output."""

import hashlib
import json
from collections import Counter
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
manifest_path = repo / "outputs/splits.json"
dataset_path = Path("/Users/bao/Downloads/train+public_test/train/train.jsonl")
catalog_path = dataset_path.with_name("train_tools_catalog.json")
manifest = json.loads(manifest_path.read_text())
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
assert digest(manifest_path) == "5ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4"
assert digest(dataset_path) == manifest["dataset_sha256"]
selected = set(manifest["partitions"]["train"])
assert all(not selected.intersection(ids) for part, ids in manifest["partitions"].items() if part != "train")
catalog = {tool["name"]: tool for app in json.loads(catalog_path.read_text())["apps"] for tool in app["tools"]}
counts = Counter()
seen = set()
for line in dataset_path.open():
    row = json.loads(line)
    if row["id"] not in selected:
        continue  # Never inspect held-out labels, requests, history or results.
    assert row["id"] not in seen
    seen.add(row["id"])
    counts["train_samples"] += 1
    calls = row["label"]["tool_calls"]
    asks = [(index, call) for index, call in enumerate(calls) if call["name"] == "sys.ask_missing_info"]
    counts["gold_calls"] += len(calls)
    counts["ask_samples"] += bool(asks)
    counts["ask_only_samples"] += bool(asks) and len(asks) == len(calls)
    counts["ask_plus_action_samples"] += bool(asks) and len(asks) < len(calls)
    for index, call in asks:
        counts["ask_calls"] += 1
        counts["ask_last"] += index == len(calls) - 1
        arguments = call["arguments"]
        target = catalog.get(arguments.get("tool_name"), {})
        params = arguments.get("params")
        if target and isinstance(params, list) and all(isinstance(p, str) for p in params):
            counts["schema_auditable_asks"] += 1
            required = target["parameters"].get("required", [])
            counts["asked_params"] += len(params)
            counts["asked_required_params"] += sum(p in required for p in params)
        else:
            counts["schema_unauditable_asks"] += 1
assert seen == selected
report = {
    "kind": "original-train-label-aggregate-no-inference",
    "source_partition": "outputs/splits.json:train",
    "source_sha256": {"splits": digest(manifest_path), "dataset": digest(dataset_path), "catalog": digest(catalog_path), "audit_script": digest(Path(__file__))},
    "selection_sha256": hashlib.sha256(json.dumps(sorted(selected), separators=(",", ":")).encode()).hexdigest(),
    "counts": dict(counts),
    "heldout_access": "No held-out labels/results inspected; only original-train rows contribute. File bytes hashed for provenance.",
    "limits": "Order/schema counts do not establish semantic missingness, derivability, model quality or latency. Required-only and grounding rules are prescribed by v3 section 7.1.",
}
output = Path(__file__).with_name("train-statistics.json")
assert not output.exists()
output.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report["counts"], sort_keys=True))

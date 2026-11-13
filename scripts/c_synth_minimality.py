"""Reuse already observed records in program-generated multi-item requests."""

from __future__ import annotations

import copy
import json

SEARCH_COLLECTIONS = {
    "grocery.search": "products",
    "ecommerce.search": "products",
    "recipes.search": "recipes",
    "event_tickets.search": "events",
}


def redundant_multi_item_reads(row):
    """Find subset lookups whose exact records were returned earlier this turn.

    The restricted family requests two actions, not separate search reports.
    Empty, changed, and previously unseen records never qualify for removal.
    """
    if row.get("meta", {}).get("family") != "multi_item":
        return []
    seen = {}
    redundant = []
    label = row["label"]
    for index, (call, result) in enumerate(
        zip(label["tool_calls"], label["tool_results"], strict=True)
    ):
        name = call["name"]
        collection = SEARCH_COLLECTIONS.get(name)
        if not collection or result.get("ok") is not True:
            continue
        records = result.get(collection, [])
        if not records or not all(isinstance(r, dict) and r.get("id") for r in records):
            continue
        keys = {
            json.dumps(record, ensure_ascii=False, sort_keys=True) for record in records
        }
        previous = seen.setdefault(name, set())
        if keys <= previous:
            redundant.append(index)
        previous.update(keys)
    return redundant


def prune_multi_item_reads(row):
    """Return a copy with redundant reads removed and metadata indices repaired."""
    redundant = set(redundant_multi_item_reads(row))
    if not redundant:
        return row
    result = copy.deepcopy(row)
    label = result["label"]
    kept = [i for i in range(len(label["tool_calls"])) if i not in redundant]
    remap = {old: new for new, old in enumerate(kept)}
    for field in ("tool_calls", "tool_results"):
        label[field] = [label[field][i] for i in kept]
    result["meta"]["read_uses"] = [
        {**use, "call": remap[use["call"]]}
        for use in result["meta"].get("read_uses", [])
        if use["call"] not in redundant
    ]
    result["meta"]["reused_observed_record_reads"] = len(redundant)
    return result

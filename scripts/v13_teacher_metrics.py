"""Prospective semantic-novelty and conservative multi-record evidence rules."""

import json
import re


def normalized(text):
    return " ".join(text.casefold().split())


def semantic_signature(calls, catalog):
    """Preserve action order and typed bindings; ignore free-text rewrites."""
    actions = []
    for call in calls:
        props = (
            catalog.get(call["name"], {}).get("parameters", {}).get("properties", {})
        )
        bindings = {}
        for key, value in call["arguments"].items():
            spec = props.get(key, {})
            if spec.get("x-match") == "fuzzy":
                continue
            typed = (
                spec.get("x-ref")
                or spec.get("enum")
                or spec.get("x-match") == "exact"
                or spec.get("format") in {"date", "time", "date-time"}
                or spec.get("type") in {"number", "integer", "boolean"}
            )
            if typed:
                bindings[key] = value
        actions.append(
            json.dumps(
                {"name": call["name"], "bindings": bindings},
                ensure_ascii=False,
                sort_keys=True,
            )
        )
    return tuple(actions)


def multi_record_bindings(request, observations, catalog):
    """Count only uniquely request-identified IDs from prior typed read records."""
    seen, matches = [], []
    request = normalized(request)
    for index, step in enumerate(observations):
        call = step["action"]
        props = (
            catalog.get(call["name"], {}).get("parameters", {}).get("properties", {})
        )
        for field, value in call["arguments"].items():
            ref = props.get(field, {}).get("x-ref")
            if not isinstance(ref, str) or not isinstance(value, str) or "." not in ref:
                continue
            namespace, collection = ref.split(".", 1)
            for previous in seen:
                old = previous["action"]
                if (
                    old["name"].split(".")[0] != namespace
                    or catalog.get(old["name"], {}).get("kind") != "read"
                ):
                    continue
                records = previous["result"].get(collection)
                if not isinstance(records, list):
                    continue
                records = [
                    r
                    for r in records
                    if isinstance(r, dict) and isinstance(r.get("id"), str)
                ]
                if len({r["id"] for r in records}) < 2 or value not in {
                    r["id"] for r in records
                }:
                    continue
                identified = set()
                for record in records:
                    # Literal ID boundaries or an exact observed name/title/label.
                    values = [
                        record[k]
                        for k in ("name", "title", "label", "display_name")
                        if isinstance(record.get(k), str)
                        and len(record[k].strip()) >= 2
                    ]
                    explicit = re.search(
                        r"(?<![\w.-])"
                        + re.escape(normalized(record["id"]))
                        + r"(?![\w.-])",
                        request,
                    )
                    if explicit or any(normalized(v) in request for v in values):
                        identified.add(record["id"])
                if identified == {value}:
                    matches.append(
                        {
                            "step": index,
                            "field": field,
                            "xref": ref,
                            "value": value,
                            "candidates": len(records),
                        }
                    )
                    break
        if step["result"].get("ok") is not False:
            seen.append(step)
    return matches

"""Opt-in v16 repairs from model-visible values; never inspect ToolEnv state."""

from __future__ import annotations

import copy
import re
import unicodedata

from .asr import edit_distance
from .environment_context import pack_entity_context

ENTITY_KEYS = frozenset(
    {
        "name",
        "title",
        "room",
        "location",
        "artist",
        "assignee",
        "item",
        "device",
        "channel",
        "station",
        "address",
        "pickup",
        "dropoff",
        "origin",
        "destination",
    }
)
EXACT_KEYS = frozenset(
    {
        "time",
        "date",
        "since",
        "start",
        "end",
        "due",
        "valid_until",
        "schedule_time",
        "date_from",
        "date_to",
        "phone",
        "phone_number",
        "email",
        "amount",
        "quantity",
    }
)
EXCLUDED = frozenset(
    {"label", "labels", "final_state", "target", "audio_text", "transcript"}
)


def normalize(value):
    text = unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def string_leaves(value, path=()):
    if isinstance(value, str):
        if 0 < len(value) <= 160 and not re.search(r"[<>\x00-\x1f]", value):
            yield path, value
    elif isinstance(value, dict):
        for key, child in value.items():
            if not key.startswith("_") and key not in EXCLUDED:
                yield from string_leaves(child, (*path, key))
    elif isinstance(value, list):
        for child in value:
            yield from string_leaves(child, path)


def visible_context(context):
    return {
        key: context[key]
        for key in ("current_time", "timezone", "location", "user_profile")
        if key in context
    }


def input_sources(item):
    """Only context and historical observations, not generated proposals or demos."""
    sources = [(None, visible_context(item.get("context", {})))]
    for turn in item.get("history", []):
        if turn.get("role") != "assistant":
            continue
        results = turn.get("tool_results", [])
        calls = turn.get("tool_calls", [])
        if isinstance(results, list):
            for index, result in enumerate(results):
                name = calls[index].get("name", "") if index < len(calls) else ""
                sources.append((name.split(".")[0] or None, result))
    return sources


def candidates_for(key, schema, tool, sources):
    if "enum" in schema:
        return sorted({s for s in schema["enum"] if isinstance(s, str)})
    reference = schema.get("x-ref")
    is_id = reference or key == "id" or key.endswith("_id")
    app = reference.split(".")[0] if reference else tool.get("app")
    choices = set()
    for source_app, value in sources:
        if is_id and source_app not in {None, app}:
            continue
        for path, text in string_leaves(value):
            field = path[-1] if path else ""
            if is_id:
                eligible = field in {key, "id"}
            elif key in EXACT_KEYS:
                eligible = field == key
            elif key == "query":
                eligible = field in ENTITY_KEYS and source_app in {None, app}
            else:
                eligible = key in ENTITY_KEYS and field in {key, "name", "title"}
            if eligible:
                choices.add(text)
    return sorted(choices)


def unique_repair(value, choices, *, exact_only=False):
    """Fixed pre-evaluation rule: <=1 edit and <=20%, exactly one candidate.

    Normalization is lossy: collisions abstain. Short values require exact
    normalized equality. Numbers and time-like strings never use edit distance.
    """
    if not isinstance(value, str) or not 0 < len(value) <= 160 or value in choices:
        return value
    text = normalize(value)
    if not text:
        return value
    eligible = []
    for candidate in choices:
        other = normalize(candidate)
        limit = 0 if exact_only or min(len(text), len(other)) < 5 else 1
        edits = edit_distance(text, other)
        if edits <= limit and edits / max(1, len(text), len(other)) <= 0.2:
            eligible.append(candidate)
    return eligible[0] if len(eligible) == 1 else value


def repair_visible_call(call, catalog, sources):
    result, changes = copy.deepcopy(call), []
    tool = catalog.get(call.get("name"), {})
    arguments = result.get("arguments")
    if not isinstance(arguments, dict):
        return result, changes
    properties = tool.get("parameters", {}).get("properties", {})
    for key, value in list(arguments.items()):
        schema = properties.get(key, {})
        if schema.get("type") != "string" or not isinstance(value, str):
            continue
        choices = candidates_for(key, schema, tool, sources)
        is_id = schema.get("x-ref") or key == "id" or key.endswith("_id")
        exact_only = key in EXACT_KEYS or (bool(re.search(r"\d", value)) and not is_id)
        repaired = unique_repair(value, choices, exact_only=exact_only)
        if repaired != value:
            arguments[key] = repaired
            changes.append(
                {
                    "argument": key,
                    "before": value,
                    "after": repaired,
                    "source": "catalogue_enum" if "enum" in schema else "visible_value",
                }
            )
    return result, changes


def asr_visible_context(row, catalog, tokenizer):
    """200-token hints from the sample's visible context/history and tool enums.

    No user transcript, current request, environment, labels or future result
    is read. This is deliberately narrower than the historical R2 environment
    extractor; its prior recall gain does not qualify this candidate.
    """
    entities = []
    for _, source in input_sources(row):
        entities.extend(
            text
            for path, text in string_leaves(source)
            if path and path[-1] in ENTITY_KEYS
        )
    for app in row.get("context", {}).get("installed_apps", {}).values():
        for name in app.get("tools", []):
            for spec in (
                catalog[name].get("parameters", {}).get("properties", {}).values()
            ):
                entities.extend(x for x in spec.get("enum", []) if isinstance(x, str))
    return pack_entity_context(list(dict.fromkeys(entities)), tokenizer, budget=200)

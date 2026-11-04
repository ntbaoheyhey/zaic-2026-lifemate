"""Opt-in, train-derived argument/read-call experiments; no model or labels here."""

import copy
import re
import unicodedata

from asr_slot_audit import NUMBER_WORDS, integer_words

from lifemate.argument_normalization import normalize_arguments, object_coercion_schema


def folded(text):
    text = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def distance(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(
                min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (x != y))
            )
        previous = current
    return previous[-1]


def values_at(value, path):
    if not path:
        return [value] if isinstance(value, str) else []
    key, *rest = path
    if key == "[]" and isinstance(value, list):
        return [x for child in value for x in values_at(child, rest)]
    if isinstance(value, dict) and key in value:
        return values_at(value[key], rest)
    return []


def closest_name(value, choices, *, max_distance, min_ratio, min_margin):
    if not isinstance(value, str) or len(value) > 160:
        return value
    choices = sorted({s for s in choices if isinstance(s, str) and 0 < len(s) <= 160})
    if value in choices:
        return value
    text = folded(value)
    ranked = []
    for candidate in choices:
        normalized = folded(candidate)
        edits = distance(text, normalized)
        ratio = 1 - edits / max(1, len(text), len(normalized))
        ranked.append((ratio, -edits, candidate))
    ranked.sort(reverse=True)
    if not ranked:
        return value
    ratio, negative_edits, candidate = ranked[0]
    second = ranked[1][0] if len(ranked) > 1 else 0
    if (
        ratio - second < min_margin
        or -negative_edits > max_distance
        or ratio < min_ratio
    ):
        return value
    return candidate


def numeric_words(value, schema):
    # No guessing units, punctuation, signs or mixed identifiers; explicit numeric
    # schemas alone may accept a fully parsed Vietnamese integer phrase.
    if (
        not isinstance(value, str)
        or len(value) > 160
        or schema.get("type") not in ("integer", "number")
        or not object_coercion_schema(schema)
    ):
        return value
    text = unicodedata.normalize("NFC", value).casefold().strip()
    if not re.fullmatch(r"[\w\s]+", text):
        return value
    words = text.split()
    if not words or not all(w in NUMBER_WORDS for w in words):
        return value
    number = integer_words(words)
    if number is None or not schema.get(
        "minimum", -float("inf")
    ) <= number <= schema.get("maximum", float("inf")):
        return value
    if "enum" in schema and number not in schema["enum"]:
        return value
    return number


def repair_call(call, catalog, initial_environment, rules, *, enabled=False):
    result = copy.deepcopy(call)
    if not enabled:
        return result
    tool = catalog.get(call.get("name"), {})
    arguments = result.get("arguments", {})
    if not isinstance(arguments, dict):
        return result
    if not object_coercion_schema(tool.get("parameters", {})):
        return result
    properties = tool.get("parameters", {}).get("properties", {})
    for key, value in list(arguments.items()):
        schema = properties.get(key, {})
        arguments[key] = numeric_words(value, schema)
    result["arguments"] = normalize_arguments(arguments, tool.get("parameters", {}))
    for rule in rules.get("entity_arguments", []):
        if rule["tool"] != call.get("name"):
            continue
        key = rule["argument"]
        # A learned association must never enable approximate identifier repair.
        path = rule["path"].split("/")
        if path[-1] not in {"name", "title", "room", "location", "artist"}:
            raise ValueError("Only textual entity paths may be repaired")
        if (
            key not in result["arguments"]
            or properties.get(key, {}).get("type") != "string"
        ):
            continue
        candidates = values_at(initial_environment.get(tool.get("app"), {}), path)
        result["arguments"][key] = closest_name(
            result["arguments"][key], candidates, **rules["matching"]
        )
    return result


def insert_reads(calls, catalog, allowed, rules, *, enabled=False, max_calls=10):
    if not enabled:
        return copy.deepcopy(calls)
    output, seen = [], set()
    for index, call in enumerate(calls):
        for rule in rules.get("reads_before_write", []):
            name = rule["read"]
            spec = catalog.get(name, {})
            if rule["write"] != call.get("name") or name in seen or name not in allowed:
                continue
            if spec.get("kind") != "read" or spec.get("parameters", {}).get("required"):
                raise ValueError(
                    "Only catalog-declared reads without required arguments"
                )
            if len(output) + len(calls) - index >= max_calls:
                continue
            output.append({"name": name, "arguments": {}})
            seen.add(name)
        output.append(copy.deepcopy(call))
        seen.add(call["name"])
    return output


def replay(
    row, prediction, catalog, runtime, root, rules, *, repair=False, reads=False
):
    """One ToolEnv executes transformed calls; return its actual calls and hash.

    This offline experiment cannot regenerate downstream LLM calls after a read
    result changes. It is not evidence that a live repair controller is equivalent.
    """
    env = runtime.ToolEnv("train", row["id"], root=root)
    initial = copy.deepcopy(env.get_state())
    allowed = {
        name
        for app in row["context"]["installed_apps"].values()
        for name in app["tools"]
    }
    calls = insert_reads(
        prediction["tool_calls"], catalog, allowed, rules, enabled=reads
    )
    for call in calls:
        call = repair_call(call, catalog, initial, rules, enabled=repair)
        env.call(call["name"], call.get("arguments", {}))
    return {
        "id": row["id"],
        "tool_calls": env.get_tool_calls(),
        "state_hash": env.get_state_hash(),
    }

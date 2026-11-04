"""Opt-in live argument repair; frozen r-postproc-args-01 rules and functions.

Extracted unchanged from research_postprocess and asr_slot_audit so deployed
inference has no dependency on research scripts or dataset labels.
"""

import copy
import re
import unicodedata

from .argument_normalization import normalize_arguments, object_coercion_schema

DIGITS = dict(
    zip(
        ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"],
        range(10),
    )
)
DIGITS.update({"mốt": 1, "tư": 4, "lăm": 5})
SCALES = {"nghìn": 1000, "ngàn": 1000, "triệu": 1000000, "tỷ": 1000000000}
NUMBER_WORDS = (
    set(DIGITS) | set(SCALES) | {"mười", "mươi", "trăm", "linh", "lẻ", "phẩy"}
)


def small_integer(words):
    if len(words) == 1:
        if words[0] in DIGITS:
            return DIGITS[words[0]]
        if re.fullmatch(r"0|[1-9]\d*", words[0]):
            return int(words[0])
    hundreds = 0
    if len(words) >= 2 and words[0] in DIGITS and words[1] == "trăm":
        hundreds = DIGITS[words[0]] * 100
        words = words[2:]
        if not words:
            return hundreds
        if words[0] in {"linh", "lẻ"}:
            return (
                hundreds + DIGITS[words[1]]
                if len(words) == 2 and words[1] in DIGITS
                else None
            )
    if words == ["mười"]:
        return hundreds + 10
    if len(words) == 2 and words[0] == "mười" and words[1] in DIGITS:
        return hundreds + 10 + DIGITS[words[1]]
    if len(words) in {2, 3} and DIGITS.get(words[0], 0) >= 2 and words[1] == "mươi":
        unit = 0 if len(words) == 2 else DIGITS.get(words[2])
        if unit is not None:
            return hundreds + DIGITS[words[0]] * 10 + unit
    return None


def integer_words(words):
    total, chunk, previous = 0, [], float("inf")
    for word in words:
        if word not in SCALES:
            chunk.append(word)
            continue
        scale = SCALES[word]
        value = small_integer(chunk)
        if value is None or not 0 < value < 1000 or scale >= previous:
            return None
        total += value * scale
        previous, chunk = scale, []
    if not chunk:
        return total if total else None
    value = small_integer(chunk)
    if value is None or (total and value >= previous):
        return None
    return total + value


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

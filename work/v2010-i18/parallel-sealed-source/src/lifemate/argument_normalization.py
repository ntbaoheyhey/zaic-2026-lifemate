"""Conservative, schema-directed E10 conversions; validation still decides validity."""

from __future__ import annotations

import copy
import math
import re
from decimal import Decimal, InvalidOperation

_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_UNRESOLVED = {"$ref", "$dynamicRef", "allOf", "anyOf", "oneOf", "not", "if"}


def object_coercion_schema(schema):
    """Whether normalization traverses this object's declared properties."""
    return (
        isinstance(schema, dict)
        and not _UNRESOLVED.intersection(schema)
        and "patternProperties" not in schema
    )


def scalar_coercion_schema(schema):
    """Whether native scalar text can safely bypass ordinary JSON decoding."""
    if not isinstance(schema, dict) or _UNRESOLVED.intersection(schema):
        return False
    types = schema.get("type", [])
    types = set(types if isinstance(types, list) else [types])
    return bool(types & {"number", "integer", "boolean"}) and types <= {
        "number",
        "integer",
        "boolean",
        "null",
    }


def _number(value, *, integer):
    if type(value) is float:
        return int(value) if integer and value.is_integer() else value
    if not isinstance(value, str):
        return value  # In particular, bool is not a number to coerce.
    text = value.strip()
    if len(text) > 4096 or not _NUMBER.fullmatch(text):
        return value
    try:
        number = Decimal(text)
        # Bound integer allocation and reject overflow/underflow instead of rounding.
        if not number.is_finite() or number.adjusted() > 308:
            return value
        if number == number.to_integral_value():
            return int(number)
        if integer:
            return value
        converted = float(number)
        if math.isfinite(converted) and Decimal(str(converted)) == number:
            return converted
    except (InvalidOperation, ValueError, OverflowError):
        pass
    return value


def _enum(value, choices):
    if not isinstance(value, str) or not isinstance(choices, list):
        return value
    # Exact spelling wins even when multiple choices share a folded spelling.
    if value in choices:
        return value
    folded = "".join(value.split()).casefold()
    matches = {
        choice
        for choice in choices
        if isinstance(choice, str) and "".join(choice.split()).casefold() == folded
    }
    return next(iter(matches)) if len(matches) == 1 else value


def normalize_arguments(value, schema):
    """Return a fresh value; never add keys, defaults, or select schema branches.

    Coerce explicit numeric/boolean types and unambiguous string enums. Traverse
    declared object properties/additionalProperties and homogeneous array items.
    Preserve strings in unions permitting strings, unknown fields, and schemas
    requiring reference/branch resolution; the runtime validates all constraints.
    """
    if not isinstance(schema, dict) or _UNRESOLVED.intersection(schema):
        return copy.deepcopy(value)
    types = schema.get("type", [])
    types = types if isinstance(types, list) else [types]
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", {})
        # Overlapping pattern constraints need resolution, not a guessed branch.
        if not object_coercion_schema(schema):
            return copy.deepcopy(value)
        return {
            key: normalize_arguments(child, properties.get(key, additional))
            for key, child in value.items()
        }
    if isinstance(value, list):
        items = schema.get("items", {})
        if "prefixItems" in schema or not isinstance(items, dict):
            return copy.deepcopy(value)
        return [normalize_arguments(child, items) for child in value]
    if isinstance(value, str) and "string" not in types:
        if "boolean" in types and value.strip().casefold() in {"true", "false"}:
            value = value.strip().casefold() == "true"
        elif "number" in types or "integer" in types:
            value = _number(value, integer="number" not in types)
    elif type(value) is float and "integer" in types and "number" not in types:
        value = _number(value, integer=True)
    return _enum(value, schema.get("enum"))

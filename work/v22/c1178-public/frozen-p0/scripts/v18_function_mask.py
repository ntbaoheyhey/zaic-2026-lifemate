"""Deterministic train-only renaming of structured function-call examples."""

from __future__ import annotations

import copy
import random
import re
import string

META = "sys.ask_missing_info"
BRANCHES = ("anyOf", "allOf", "oneOf")


def property_names(schema):
    if not isinstance(schema, dict):
        return set()
    if any(key in schema for key in ("$ref", "patternProperties", "dependencies")):
        raise ValueError("Unsupported parameter schema needs an explicit mapping")
    names = set(schema.get("properties", {}))
    for child in schema.get("properties", {}).values():
        names.update(property_names(child))
    for key in ("items", "additionalProperties"):
        names.update(property_names(schema.get(key)))
    for key in BRANCHES:
        for child in schema.get(key, []):
            names.update(property_names(child))
    return names


def rename_schema(schema, names):
    if not isinstance(schema, dict):
        return copy.deepcopy(schema)
    result = copy.deepcopy(schema)
    if "properties" in schema:
        result["properties"] = {
            names[key]: rename_schema(value, names)
            for key, value in schema["properties"].items()
        }
    if "required" in schema:
        result["required"] = [names[key] for key in schema["required"]]
    for key in ("items", "additionalProperties"):
        if key in schema:
            result[key] = rename_schema(schema[key], names)
    for key in BRANCHES:
        if key in schema:
            result[key] = [rename_schema(child, names) for child in schema[key]]
    if "dependentRequired" in schema:
        result["dependentRequired"] = {
            names[key]: [names[value] for value in values]
            for key, values in schema["dependentRequired"].items()
        }
    return result


def rename_values(value, schema, names):
    """Change argument keys by schema, preserving scalar and free-form values."""
    if not isinstance(schema, dict):
        return copy.deepcopy(value)
    if isinstance(value, list):
        return [rename_values(v, schema.get("items", {}), names) for v in value]
    if not isinstance(value, dict):
        return copy.deepcopy(value)
    properties = dict(schema.get("properties", {}))
    for key in BRANCHES:
        for branch in schema.get(key, []):
            for name, child in branch.get("properties", {}).items():
                if name in properties and properties[name] != child:
                    raise ValueError("Ambiguous argument schema branches")
                properties[name] = child
    return {
        names[key] if key in properties else key: rename_values(
            item, properties.get(key, schema.get("additionalProperties", {})), names
        )
        for key, item in value.items()
    }


def replace_identifiers(text, mapping):
    if not mapping:
        return text
    pattern = (
        r"(?<![\w.])(?:"
        + "|".join(re.escape(key) for key in sorted(mapping, key=len, reverse=True))
        + r")(?![\w.])"
    )
    return re.sub(pattern, lambda match: mapping[match[0]], text)


def rename_annotations(value, mapping):
    if isinstance(value, dict):
        return {
            k: replace_identifiers(v, mapping)
            if k in ("description", "title") and isinstance(v, str)
            else rename_annotations(v, mapping)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [rename_annotations(v, mapping) for v in value]
    return value


def augment(messages, target, tools, *, seed, mask_ratio=2 / 3):
    """Mask one example consistently, then shuffle all available tools.

    The control meta API remains fixed, but its tool_name/params referents follow
    the renamed target. Observations and arbitrary argument values stay intact.
    """
    if not 0 <= mask_ratio <= 1:
        raise ValueError("Mask ratio outside [0,1]")
    rng = random.Random(seed)
    schemas = {tool["function"]["name"]: tool["function"] for tool in tools}
    if len(schemas) != len(tools):
        raise ValueError("Duplicate tool name")
    masked = rng.random() < mask_ratio
    occupied = set(schemas)
    for spec in schemas.values():
        occupied.update(property_names(spec["parameters"]))

    def fresh(prefix):
        while True:
            value = prefix + "".join(rng.choices(string.ascii_lowercase, k=8))
            if value not in occupied:
                occupied.add(value)
                return value

    apps = {name.split(".")[0] for name in schemas if name != META}
    app_map = {app: fresh("a_") if masked else app for app in sorted(apps)}
    tool_map, params = {}, {}
    for name, spec in sorted(schemas.items()):
        tool_map[name] = (
            app_map[name.split(".")[0]] + "." + fresh("f_")
            if masked and name != META
            else name
        )
        params[name] = {
            key: fresh("p_") if masked and name != META else key
            for key in sorted(property_names(spec["parameters"]))
        }

    def action(call):
        old = call["name"]
        if old not in schemas:
            # Historical tools can be unavailable in the current tool set.
            return copy.deepcopy(call)
        arguments = rename_values(
            call.get("arguments", {}), schemas[old]["parameters"], params[old]
        )
        if old == META:
            referred = call["arguments"]["tool_name"]
            arguments["tool_name"] = tool_map.get(referred, referred)
            arguments["params"] = [
                params.get(referred, {}).get(p, p) for p in call["arguments"]["params"]
            ]
        return {**copy.deepcopy(call), "name": tool_map[old], "arguments": arguments}

    def message(row):
        result = copy.deepcopy(row)
        for call in result.get("tool_calls", []):
            call["function"] = action(call["function"])
        if result.get("role") == "tool":
            result["name"] = tool_map.get(result.get("name"), result.get("name"))
        elif isinstance(result.get("content"), str):
            result["content"] = replace_identifiers(
                result["content"], {**app_map, **tool_map}
            )
        return result

    new_tools = copy.deepcopy(tools)
    for tool in new_tools:
        spec = tool["function"]
        old = spec["name"]
        spec["name"] = tool_map[old]
        spec["parameters"] = rename_schema(spec["parameters"], params[old])

        # Descriptions retain semantics, including explicit identifier references.
        tool["function"] = rename_annotations(spec, {**tool_map, **params[old]})
    rng.shuffle(new_tools)
    return {
        "messages": [message(row) for row in messages],
        "target": message(target),
        "tools": new_tools,
        "mapping": {"apps": app_map, "tools": tool_map, "parameters": params},
        "masked": masked,
    }

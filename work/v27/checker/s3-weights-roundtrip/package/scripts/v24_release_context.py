"""Overflow-only prompt reduction for the offline release.

In-budget prompts are untouched. Remove oldest complete exchanges first, then
catalog prose, then old agent exchanges. Preserve the current request and valid
tool schemas. Oversized residual content is explicitly marked as truncated.
"""

import copy
import time

from lifemate.prompt_render import render_chat

CURRENT_REQUEST = "YÊU CẦU CUỐI CẦN THỰC HIỆN:\n"
MARKER = "\n[Content truncated to fit the context budget]\n"


def compact_schema(value):
    if isinstance(value, list):
        return [compact_schema(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, item in value.items():
        if key in {"description", "title", "examples", "$comment"}:
            continue
        if key in {"properties", "$defs", "definitions", "patternProperties"}:
            result[key] = {name: compact_schema(spec) for name, spec in item.items()}
        elif key in {"enum", "const", "default"}:
            result[key] = copy.deepcopy(item)
        else:
            result[key] = compact_schema(item)
    return result


def fit_context(tokenizer, messages, tools, max_tokens, limit, deadline):
    """Return a bounded prompt and count-only evidence, or no prompt if impossible."""
    budget = limit - max_tokens

    def size(items, catalog):
        if time.monotonic() >= deadline:
            raise TimeoutError("Context reduction reached the sample deadline")
        return len(
            render_chat(
                tokenizer,
                items,
                tools=catalog,
                tokenize=True,
                return_dict=False,
            )
        )

    before = size(messages, tools)
    receipt = {
        "prompt_tokens_before": before,
        "prompt_tokens_after": before,
        "max_new_tokens": max_tokens,
        "context_limit": limit,
        "dropped_history_messages": 0,
        "dropped_agent_messages": 0,
        "catalog_prose_removed": False,
        "dropped_tools": [],
        "truncated_messages": 0,
    }
    if before <= budget:
        return messages, tools, receipt
    items, catalog = copy.deepcopy(messages), copy.deepcopy(tools)

    def fits():
        receipt["prompt_tokens_after"] = size(items, catalog)
        return receipt["prompt_tokens_after"] <= budget

    current = next(
        (
            i
            for i in range(len(items) - 1, -1, -1)
            if items[i].get("role") == "user"
            and items[i].get("content", "").startswith(CURRENT_REQUEST)
        ),
        None,
    )
    if current is None:
        current = next(
            (
                i
                for i in range(len(items) - 1, -1, -1)
                if items[i].get("role") == "user"
            ),
            len(items) - 1,
        )
    # A history group contains its user turn, assistant calls and all tool replies.
    first = next(
        (i for i, item in enumerate(items) if item.get("role") != "system"), current
    )
    while first < current:
        end = next(
            (i for i in range(first + 1, current) if items[i].get("role") == "user"),
            current,
        )
        count = end - first
        del items[first:end]
        current -= count
        receipt["dropped_history_messages"] += count
        if fits():
            return items, catalog, receipt
    if catalog:
        for tool in catalog:
            function = tool.get("function", {})
            for key in ("description", "returns"):
                function.pop(key, None)
            if "parameters" in function:
                function["parameters"] = compact_schema(function["parameters"])
        receipt["catalog_prose_removed"] = True
        if fits():
            return items, catalog, receipt
    # Drop complete old agent exchanges, retaining the latest one when possible.
    while current + 1 < len(items):
        end = next(
            (
                i
                for i in range(current + 2, len(items))
                if items[i].get("role") == "assistant"
            ),
            len(items),
        )
        receipt["dropped_agent_messages"] += end - current - 1
        del items[current + 1 : end]
        if fits():
            return items, catalog, receipt
    # Keep the catalog if shortening residual message content alone can fit.
    minimal_items = copy.deepcopy(items)
    for item in minimal_items:
        content = item.get("content")
        if isinstance(content, str) and len(content) > len(MARKER):
            prefix = CURRENT_REQUEST if content.startswith(CURRENT_REQUEST) else ""
            item["content"] = prefix + MARKER
    # Whole schemas remain valid; never slice JSON or remove required properties.
    if catalog and size(minimal_items, catalog) > budget:
        original_catalog = catalog
        removable = [
            index
            for index, tool in enumerate(catalog)
            if tool.get("function", {}).get("name") != "sys.ask_missing_info"
        ]

        def prefix(keep):
            dropped = set(removable[keep:])
            return [
                tool for index, tool in enumerate(original_catalog) if index not in dropped
            ]

        # Retain the largest measured prefix of whole schemas. A linear scan
        # re-tokenizes a large catalog twice per tool and can exhaust the sample
        # deadline before generation. This takes logarithmically many renders.
        low, high, keep = 0, len(removable) - 1, 0
        while low <= high:
            middle = (low + high) // 2
            if size(minimal_items, prefix(middle)) <= budget:
                keep = middle
                low = middle + 1
            else:
                high = middle - 1
        catalog = prefix(keep)
        receipt["dropped_tools"] = [
            original_catalog[index].get("function", {}).get("name", "")
            for index in reversed(removable[keep:])
        ]
        if fits():
            return items, catalog, receipt
    # Pathological single-turn inputs can exceed the entire context on their own.
    # Preserve both ends, the request marker, and an explicit omission marker.
    for index in sorted(
        range(len(items)), key=lambda i: len(items[i].get("content", "")), reverse=True
    ):
        content = items[index].get("content")
        if not isinstance(content, str) or len(content) <= len(MARKER):
            continue
        prefix = CURRENT_REQUEST if content.startswith(CURRENT_REQUEST) else ""
        ids = tokenizer.encode(content[len(prefix) :], add_special_tokens=False)
        low, high, best = 0, len(ids), None
        while low <= high:
            keep = (low + high) // 2
            left = (keep + 1) // 2
            right = keep // 2
            items[index]["content"] = (
                prefix
                + tokenizer.decode(ids[:left], skip_special_tokens=False)
                + MARKER
                + (
                    tokenizer.decode(ids[-right:], skip_special_tokens=False)
                    if right
                    else ""
                )
            )
            if fits():
                best = items[index]["content"]
                low = keep + 1
            else:
                high = keep - 1
        receipt["truncated_messages"] += 1
        items[index]["content"] = best if best is not None else prefix + MARKER
        if fits():
            return items, catalog, receipt
    receipt["status"] = "irreducible_context_overflow"
    return None, None, receipt

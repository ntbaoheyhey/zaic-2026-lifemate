"""Schema-bound tool documentation shared by native inference and training."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path


def schema_sha256(parameters):
    """Hash the full canonical parameter schema, including its annotations."""
    raw = json.dumps(
        parameters,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def validate_cards(cards):
    if not isinstance(cards, list):
        raise TypeError("Tool cards must be a list")
    seen = set()
    for card in cards:
        if not isinstance(card, dict):
            raise TypeError("A tool card must be an object")
        name, digest = card.get("tool"), card.get("schema_sha256")
        if not isinstance(name, str) or not name or not isinstance(digest, str):
            raise ValueError("A tool card needs its tool name and schema SHA256")
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid tool-card schema SHA256")
        if (name, digest) in seen:
            raise ValueError("Duplicate tool-card name/schema pair")
        seen.add((name, digest))
        if not isinstance(card.get("text"), str) or len(card["text"]) > 400:
            raise ValueError("Tool-card text exceeds 400 characters or is not text")
        params = card.get("params")
        if not isinstance(params, dict) or any(
            not isinstance(k, str) or not isinstance(v, str) or len(v) > 80
            for k, v in params.items()
        ):
            raise ValueError("Parameter card text must be at most 80 characters")
        if (
            not isinstance(card.get("sources"), list)
            or not card["sources"]
            or any(
                not isinstance(source, str) or not source for source in card["sources"]
            )
        ):
            raise ValueError("Tool cards require recorded sources")
    return cards


def load_tool_cards(option):
    """Load only an explicitly pinned file; None is the byte-identical control."""
    if option is None:
        return None
    if not isinstance(option, dict) or set(option) != {"path", "sha256"}:
        raise ValueError("tool_cards must contain exactly path and sha256")
    try:
        data = Path(option["path"]).read_bytes()
    except FileNotFoundError:
        # Optional documentation must not disable an otherwise valid agent.
        # A present file with a wrong pin is still rejected below.
        return None
    if hashlib.sha256(data).hexdigest() != option["sha256"]:
        raise ValueError("Tool-cards file differs from its SHA256 pin")
    document = json.loads(data)
    return validate_cards(
        document.get("cards") if isinstance(document, dict) else document
    )


def cards_for_row(cards, row_key, *, dropout=0.0, seed=2026):
    """Independent fixed per-row/per-tool dropout, unaffected by worker order."""
    if not isinstance(dropout, (int, float)) or not 0 <= dropout <= 1:
        raise ValueError("Card dropout must be between zero and one")
    if cards is None or dropout == 0:
        return cards
    if not isinstance(row_key, str) or not row_key:
        raise ValueError("Card dropout requires a stable source row key")
    result = []
    for card in cards:
        key = json.dumps([seed, row_key, card["tool"], card["schema_sha256"]])
        draw = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big") / 2**64
        if draw >= dropout:
            result.append(card)
    return result


class ToolCardSpecs(list):
    """A tool list plus originals needed to remove only added documentation."""

    def __init__(self, values, originals, applied):
        super().__init__(values)
        self.originals = originals
        self.applied = tuple(applied)


def apply_tool_cards(tools, cards):
    """Merge descriptions only when BOTH the name and parameter hash match.

    Neither input is mutated. Unknown tools and changed private schemas retain
    the organisers' complete original spec, including all executable constraints.
    """
    if cards is None or not cards or tools is None:
        return tools
    validate_cards(cards)
    originals = tools.originals if isinstance(tools, ToolCardSpecs) else tools
    index = {(c["tool"], c["schema_sha256"]): c for c in cards}
    result, applied = list(originals), []
    for i, tool in enumerate(originals):
        function = tool["function"]
        card = index.get(
            (function["name"], schema_sha256(function.get("parameters", {})))
        )
        if card is None:
            continue
        properties = function.get("parameters", {}).get("properties", {})
        if set(card["params"]) - properties.keys():
            raise ValueError("Tool card documents a parameter absent from its schema")
        result[i] = copy.deepcopy(tool)
        target = result[i]["function"]
        for obj, text in [(target, card["text"])] + [
            (target["parameters"]["properties"][name], text)
            for name, text in card["params"].items()
        ]:
            if text:
                original = obj.get("description", "")
                obj["description"] = original + ("\n" if original else "") + text
        if result[i] != tool:
            applied.append(i)
    return ToolCardSpecs(result, originals, applied) if applied else tools


def fit_tool_cards(
    tools,
    tokenizer,
    messages,
    *,
    context_limit=16384,
    reserve_tokens=0,
    add_generation_prompt=True,
):
    """Drop the largest added cards before the existing context-limit check.

    Re-measure the actual chat template after each removal. Never truncate the
    request, observations, targets, or the organisers' original schema.
    """
    if not isinstance(tools, ToolCardSpecs):
        return tools
    if not 1 <= context_limit <= 16384 or not 0 <= reserve_tokens < context_limit:
        raise ValueError("Invalid tool-card context budget")
    from .prompt_render import render_chat

    def tokens(value):
        return len(tokenizer.encode(value, add_special_tokens=False))

    def size(values):
        text = render_chat(
            tokenizer,
            messages,
            tools=values,
            add_generation_prompt=add_generation_prompt,
        )
        return tokens(text) + reserve_tokens

    result = list(tools)
    if size(result) <= context_limit:
        return result
    sizes = {
        i: tokens(json.dumps(tools[i], ensure_ascii=False))
        - tokens(json.dumps(tools.originals[i], ensure_ascii=False))
        for i in tools.applied
    }
    for i in sorted(tools.applied, key=lambda i: (-sizes[i], i)):
        result[i] = tools.originals[i]
        if size(result) <= context_limit:
            break
    return result

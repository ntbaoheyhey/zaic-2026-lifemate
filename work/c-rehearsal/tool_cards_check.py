"""Independent CPU checks of a lane's card functions with invented fixtures.

Read the source tree without editing it. Use a local tokenizer, never weights.
These function/prompt checks do not qualify a release image or GPU inference.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tool(index):
    return {
        "type": "function",
        "function": {
            "name": f"invented_probe_{index}.put",
            "description": "Store an invented measurement in this fixture.",
            "parameters": {
                "type": "object",
                "properties": {
                    "value": {"type": "number", "description": "Measurement."},
                    "unit": {"type": "string", "enum": ["fixture_a", "fixture_b"]},
                    "metadata": {
                        "type": "object",
                        "properties": {"verified": {"type": "boolean"}},
                    },
                },
                "required": ["value", "unit"],
                "additionalProperties": False,
            },
        },
    }


def run(source, tokenizer_path, directory):
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false"
    )
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source / "src"))
    names = ["src/lifemate/tool_cards.py", "src/lifemate/prompt_render.py"]
    before = {name: sha(source / name) for name in names}
    from transformers import AutoTokenizer

    from lifemate import tool_cards as implementation
    from lifemate.prompt_render import render_chat

    tokenizer = AutoTokenizer.from_pretrained(
        str(tokenizer_path), local_files_only=True, trust_remote_code=False
    )
    specs = [tool(i) for i in range(24)]
    cards = [
        {
            "tool": spec["function"]["name"],
            "schema_sha256": implementation.schema_sha256(
                spec["function"]["parameters"]
            ),
            "text": ("Invented documentation. " * 20)[: 80 + 12 * i],
            "params": {"value": "Read the measurement from this invented request."},
            "sources": ["program-invented rehearsal fixture"],
        }
        for i, spec in enumerate(specs)
    ]
    messages = [
        {"role": "system", "content": "Use the supplied fixture tools."},
        {"role": "user", "content": "Store measurement 7 using fixture_a."},
    ]
    original_specs, original_cards = copy.deepcopy(specs), copy.deepcopy(cards)

    def prompt(values, chat=None):
        return render_chat(tokenizer, chat or messages, tools=values)

    def count(values, chat):
        return len(tokenizer.encode(prompt(values, chat), add_special_tokens=False))

    cases = []

    def check(name, function):
        started = time.monotonic()
        try:
            details = function()
            cases.append({"case": name, "pass": True, "details": details})
        except Exception as exc:  # noqa: BLE001 -- retain every independent case result
            cases.append(
                {
                    "case": name,
                    "pass": False,
                    "error": type(exc).__name__,
                    "detail": str(exc),
                }
            )
        cases[-1]["seconds"] = round(time.monotonic() - started, 6)

    def disabled_absent():
        baseline = prompt(specs)
        off = implementation.apply_tool_cards(
            specs, implementation.load_tool_cards(None)
        )
        assert prompt(off).encode() == baseline.encode(), "Option-off prompt changed"
        assert (
            prompt(implementation.apply_tool_cards(specs, [])).encode()
            == baseline.encode()
        )
        absent = directory / "intentionally-absent-cards.json"
        assert not absent.exists(), "Harness absent fixture unexpectedly exists"
        fallback = implementation.load_tool_cards(
            {"path": str(absent), "sha256": "0" * 64}
        )
        assert (
            prompt(implementation.apply_tool_cards(specs, fallback)).encode()
            == baseline.encode()
        )
        return {"off": "identical", "empty": "identical", "absent_file": "identical"}

    def mismatch():
        checked = []
        for variant in ["type", "enum", "nested", "required", "annotation"]:
            changed = copy.deepcopy(specs[:1])
            parameters = changed[0]["function"]["parameters"]
            if variant == "type":
                parameters["properties"]["value"]["type"] = "string"
            elif variant == "enum":
                parameters["properties"]["unit"]["enum"].append("fixture_c")
            elif variant == "nested":
                parameters["properties"]["metadata"]["properties"]["verified"][
                    "type"
                ] = "string"
            elif variant == "required":
                parameters["required"].append("metadata")
            else:
                parameters["properties"]["value"]["description"] += " Revised schema."
            output = implementation.apply_tool_cards(changed, cards[:1])
            assert output == changed, f"Schema mismatch applied a card: {variant}"
            assert prompt(output).encode() == prompt(changed).encode()
            checked.append(variant)
        return {"unchanged_variants": checked}

    def unknown():
        output = implementation.apply_tool_cards(specs[:2], cards[:1])
        assert output[0] != specs[0], "Known-card positive control did not apply"
        assert output[1] == specs[1], "Uncarded tool changed in a mixed catalog"
        assert prompt(implementation.apply_tool_cards(specs[1:2], cards[:1])) == prompt(
            specs[1:2]
        )
        return {"known_card_applied": True, "uncarded_tool_unchanged": True}

    def overflow():
        augmented = implementation.apply_tool_cards(specs, cards)
        reserve = 256
        overhead = count(augmented, messages) - count(specs, messages)
        assert overhead > 100, "Invented fixture is too small to test card removal"
        target = 16384 - reserve - max(24, overhead // 3)
        left, right = 0, 16384
        while left < right:
            middle = (left + right + 1) // 2
            chat = [messages[0], {"role": "user", "content": "fixture " * middle}]
            if count(specs, chat) <= target:
                left = middle
            else:
                right = middle - 1
        chat = [messages[0], {"role": "user", "content": "fixture " * left}]
        unchanged_chat = copy.deepcopy(chat)
        base = count(specs, chat) + reserve
        before_tokens = count(augmented, chat) + reserve
        assert base <= 16384 < before_tokens, (
            "Harness did not create card-only overflow"
        )
        output = implementation.fit_tool_cards(
            augmented, tokenizer, chat, context_limit=16384, reserve_tokens=reserve
        )
        after_tokens = count(output, chat) + reserve
        removed = [i for i in range(len(specs)) if output[i] == specs[i]]
        assert removed and after_tokens <= 16384, "Card overflow was not resolved"
        assert len(output) == len(specs), "An organiser tool was lost"
        assert all(output[i] in [specs[i], augmented[i]] for i in range(len(specs)))
        assert chat == unchanged_chat, "Original messages were changed"
        sizes = {
            i: len(
                tokenizer.encode(
                    json.dumps(augmented[i], ensure_ascii=False),
                    add_special_tokens=False,
                )
            )
            - len(
                tokenizer.encode(
                    json.dumps(specs[i], ensure_ascii=False), add_special_tokens=False
                )
            )
            for i in range(len(specs))
        }
        priority = sorted(sizes, key=lambda i: (-sizes[i], i))
        assert set(removed) == set(priority[: len(removed)]), (
            "Largest cards were not removed first"
        )
        return {
            "base_with_reserve": base,
            "cards_with_reserve": before_tokens,
            "after_with_reserve": after_tokens,
            "reserve": reserve,
            "cards_dropped": len(removed),
            "tools_preserved": len(output),
            "messages_unchanged": True,
            "largest_first": True,
        }

    check("cards-disabled-and-absent", disabled_absent)
    check("cards-schema-mismatch", mismatch)
    check("cards-tool-without-card", unknown)
    check("cards-overflow", overflow)
    after = {name: sha(source / name) for name in names}
    stable = before == after
    inputs_unchanged = specs == original_specs and cards == original_cards
    return {
        "time": datetime.now(timezone.utc).isoformat(),
        "pass": stable and inputs_unchanged and all(c["pass"] for c in cases),
        "cases": cases,
        "source_sha256": before,
        "source_unchanged": stable,
        "inputs_unchanged": inputs_unchanged,
        "tokenizer_sha256": {
            p.name: sha(p)
            for p in tokenizer_path.iterdir()
            if p.is_file()
            and p.name
            in ["tokenizer.json", "tokenizer_config.json", "chat_template.jinja"]
        },
        "scope": "Native tokenizer and real card functions; program-invented schemas and messages. No model, ToolEnv agent execution, frozen source or image qualification. Missing-file exception is a hook-level failure, not evidence of a deployed Docker crash.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["source", "tokenizer", "directory"]:
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    directory = args.directory.resolve()
    if directory.exists() or not directory.is_relative_to(
        Path("outputs/handoff/v22/C").resolve()
    ):
        parser.error("Use a fresh lane C receipt directory")
    directory.mkdir(parents=True)
    result = run(args.source.resolve(), args.tokenizer.resolve(), directory)
    (directory / "receipt.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "pass": result["pass"],
                "source_unchanged": result["source_unchanged"],
                "cases": [{k: c[k] for k in ["case", "pass"]} for c in result["cases"]],
            }
        )
    )
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

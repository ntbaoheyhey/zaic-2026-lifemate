"""CPU-only T-002 parity audit against the frozen pre-refactor renderer."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

from build_trajectories import step_examples

from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.prompt_render import assert_render_parity, render_chat, render_pair
from lifemate.run_io import atomic_json


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class RecordingTokenizer:
    def __init__(self, tokenizer):
        self.tokenizer = tokenizer
        self.requests = []

    def encode(self, *args, **kwargs):
        return self.tokenizer.encode(*args, **kwargs)

    def apply_chat_template(self, messages, **kwargs):
        if kwargs.get("add_generation_prompt"):
            self.requests.append((copy.deepcopy(messages), copy.deepcopy(kwargs)))
        return self.tokenizer.apply_chat_template(messages, **kwargs)


def require_mismatch(expected, actual):
    try:
        assert_render_parity(expected, actual)
    except ValueError:
        return
    raise AssertionError("Intentional render mutation escaped the contract")


def mutation_checks(tokenizer):
    tools = [
        {
            "type": "function",
            "function": {
                "name": "notes.write",
                "description": "Save a note",
                "parameters": {
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                },
            },
        }
    ]
    messages = [
        {"role": "system", "content": "Use observed values only."},
        {"role": "user", "content": "Ghi nhớ công việc"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "call_0_0",
                    "type": "function",
                    "function": {
                        "name": "notes.write",
                        "arguments": {"text": "Kiểm tra"},
                    },
                }
            ],
        },
        {
            "role": "tool",
            "name": "notes.write",
            "tool_call_id": "call_0_0",
            "content": '{"ok":true,"id":"n1"}',
        },
    ]
    target = {"role": "assistant", "content": ""}
    expected = render_pair(messages, target, tools, tokenizer)
    checked = []
    for index, label in ((0, "system"), (1, "history"), (3, "observation")):
        changed = copy.deepcopy(messages)
        changed[index]["content"] += "!"
        require_mismatch(expected, render_pair(changed, target, tools, tokenizer))
        checked.append(label)
    changed = copy.deepcopy(tools)
    changed[0]["function"]["description"] += "!"
    require_mismatch(expected, render_pair(messages, target, changed, tokenizer))
    checked.append("catalog")
    for key in expected:
        changed = dict(expected)
        changed[key] += " " if isinstance(changed[key], str) else 1
        require_mismatch(expected, changed)
        checked.append(key)
    no_header = render_chat(
        tokenizer, messages, tools=tools, add_generation_prompt=False
    )
    require_mismatch(expected, {**expected, "prompt": no_header})
    checked.append("generation_header")
    if "<|im_end|>" not in expected["completion"]:
        raise AssertionError("Missing historical Qwen stop token")
    require_mismatch(
        expected,
        {**expected, "completion": expected["completion"].replace("<|im_end|>", "")},
    )
    checked.append("stop_token")
    long_messages = [{"role": "user", "content": "a " * 16200}]
    long_pair = render_pair(long_messages, target, None, tokenizer)
    assert_render_parity(
        long_pair,
        render_pair(
            long_messages,
            target,
            None,
            tokenizer,
            context_limit=long_pair["total_tokens"],
        ),
    )
    try:
        render_pair(
            long_messages,
            target,
            None,
            tokenizer,
            context_limit=long_pair["total_tokens"] - 1,
        )
    except ValueError:
        checked.append("overlength_hard_failure")
    else:
        raise AssertionError("Overlength pair accepted")
    return checked, long_pair["total_tokens"]


def audit(root, legacy_path, output):
    from transformers import AutoTokenizer

    if output.exists():
        raise ValueError("Use a fresh receipt path")
    spec = importlib.util.spec_from_file_location(
        "legacy_build_trajectories", legacy_path
    )
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    model = Path("models/v10-d-main-4bit")
    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
    catalog = tools_from_catalog(root, "train")
    replay_path = Path("outputs/p4-g3-gold-01/replay.jsonl")
    train = set(
        json.loads(Path("outputs/splits.json").read_text())["partitions"]["train"]
    )
    trajectories = [r for r in read_jsonl(replay_path) if r["id"] in train]
    by_id = {r["id"]: r for r in trajectories}
    ranked = sorted(
        by_id, key=lambda s: hashlib.sha256(("T-002:" + s).encode()).digest()
    )
    selected = ranked[:16]
    for predicate in (
        lambda r: not r["steps"],
        lambda r: bool(r["item"].get("history")),
        lambda r: any(
            s["action"]["name"] == "sys.ask_missing_info" for s in r["steps"]
        ),
    ):
        selected += next(([i] for i in ranked if predicate(by_id[i])), [])
    selected += [max(ranked, key=lambda i: len(by_id[i]["steps"]))]
    checked, max_tokens, overlength = 0, 0, 0
    for ident in dict.fromkeys(selected):
        trajectory = by_id[ident]
        frozen = list(legacy.step_examples(trajectory, catalog, "native", tokenizer))
        recorder = RecordingTokenizer(tokenizer)
        try:
            actual = list(step_examples(trajectory, catalog, "native", recorder))
        except ValueError as error:
            if max(
                p["total_tokens"] for p in frozen
            ) <= 16384 or "context limit" not in str(error):
                raise
            overlength += 1
            continue
        if len(frozen) != len(actual) or len(recorder.requests) != len(actual):
            raise AssertionError("Assistant step count changed")
        for before, after, (messages, kwargs) in zip(
            frozen, actual, recorder.requests, strict=True
        ):
            assert_render_parity(before, after)
            token_ids = render_chat(
                tokenizer,
                messages,
                tools=kwargs.get("tools"),
                tokenize=True,
                return_dict=False,
            )
            if token_ids != tokenizer.encode(
                before["prompt"], add_special_tokens=False
            ):
                raise AssertionError("Inference token IDs differ from training prefix")
            if tokenizer.encode(
                before["prompt"] + before["completion"], add_special_tokens=False
            ) != tokenizer.encode(
                after["prompt"] + after["completion"], add_special_tokens=False
            ):
                raise AssertionError("Full target token IDs changed")
            checked += 1
            max_tokens = max(max_tokens, after["total_tokens"])
    mutations, boundary = mutation_checks(tokenizer)
    report = {
        "ticket": "T-002",
        "status": "pass",
        "scope": "CPU tokenizer only; train replay; no model weights or dev-A",
        "sources": len(set(selected)),
        "prefixes_checked": checked,
        "max_replayed_tokens": max_tokens,
        "overlength_sources_hard_rejected": overlength,
        "near_limit_tokens": boundary,
        "mutation_checks": mutations,
        "selected_ids": list(dict.fromkeys(selected)),
        "provenance": {
            str(p): digest(p)
            for p in (
                legacy_path,
                replay_path,
                model / "tokenizer_config.json",
                Path("src/lifemate/prompt_render.py"),
            )
        },
    }
    atomic_json(output, report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--legacy", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.root, args.legacy, args.output)
    print(
        json.dumps(
            {k: v for k, v in report.items() if k not in {"selected_ids", "provenance"}}
        )
    )

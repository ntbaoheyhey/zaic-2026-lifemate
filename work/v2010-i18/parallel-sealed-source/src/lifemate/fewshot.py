"""Frozen original-train demonstrations with exact per-request token accounting."""

from __future__ import annotations

import copy
import hashlib
import json
import time
from collections.abc import Mapping
from pathlib import Path

from .prompt_render import render_chat


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


class FewShotBank:
    def __init__(self, directory, original_manifest="outputs/splits.json"):
        directory = Path(directory)
        manifest_path = directory / "manifest.json"
        examples_path = directory / "examples.jsonl"
        manifest = json.loads(manifest_path.read_text())
        original = json.loads(Path(original_manifest).read_text())
        if (
            manifest["original_manifest_sha256"] != digest(original_manifest)
            or manifest["dataset_sha256"] != original["dataset_sha256"]
            or manifest["examples_sha256"] != digest(examples_path)
        ):
            raise ValueError("Few-shot source/data provenance mismatch")
        allowed = set(manifest["allowed_source_ids"])
        if not allowed <= set(original["partitions"]["train"]):
            raise ValueError("Few-shot sources are outside original train")
        examples = [json.loads(line) for line in examples_path.read_text().splitlines()]
        ids = [row["id"] for row in examples]
        if len(ids) != len(set(ids)) or not set(ids) <= allowed:
            raise ValueError("Duplicate or unapproved few-shot source IDs")
        for row in examples:
            if set(row) != {
                "id",
                "apps",
                "tool_names",
                "messages",
                "actual_calls",
                "reference_tokens",
            }:
                raise ValueError("Unexpected fields in few-shot bank")
            if not all(
                isinstance(x, str)
                for x in [row["id"], *row["apps"], *row["tool_names"]]
            ):
                raise ValueError("Malformed few-shot metadata")
            names = set()
            for message in row["messages"]:
                role = message.get("role")
                keys = {
                    "user": {"role", "content"},
                    "assistant": {"role", "content", "tool_calls"},
                    "tool": {"role", "content", "name", "tool_call_id"},
                }.get(role)
                if (
                    keys is None
                    or set(message) - keys
                    or not isinstance(message.get("content", ""), str)
                ):
                    raise ValueError(
                        "Demonstrations cannot add system roles or supervision envelopes"
                    )
                for call in message.get("tool_calls", []):
                    function = call.get("function", {})
                    if set(function) != {"name", "arguments"} or not isinstance(
                        function["arguments"], dict
                    ):
                        raise ValueError("Malformed demonstration tool call")
                    names.add(function["name"])
                if role == "tool":
                    names.add(message["name"])
            if names != set(row["tool_names"]):
                raise ValueError("Tool metadata differs from demonstration messages")
        self.examples = examples
        self.pin = {
            "manifest_sha256": digest(manifest_path),
            "examples_sha256": digest(examples_path),
            "original_manifest_sha256": digest(original_manifest),
        }

    def candidates(self, item, allowed_tools, source_id):
        apps = set(item["context"]["installed_apps"])
        candidates = [
            row
            for row in self.examples
            if row["id"] != source_id
            and apps & set(row["apps"])
            and set(row["tool_names"]) <= allowed_tools
        ]
        return sorted(
            candidates,
            key=lambda row: (
                -len(apps & set(row["apps"])),
                len(set(row["apps"]) - apps),
                row["reference_tokens"],
                row["id"],
            ),
        )[:32]


def inject(messages, examples):
    if not examples:
        return messages
    if not messages or messages[0].get("role") != "system":
        raise ValueError(
            "Native few-shot injection requires the current system/context"
        )
    demonstrations = []
    for index, example in enumerate(examples):
        rows = copy.deepcopy(example["messages"])
        for message in rows:
            for call in message.get("tool_calls", []):
                if "id" in call:
                    call["id"] = f"demo_{index}_{call['id']}"
            if "tool_call_id" in message:
                message["tool_call_id"] = f"demo_{index}_{message['tool_call_id']}"
        demonstrations.extend(rows)
    demonstrations.append(
        {
            "role": "user",
            "content": "Kết thúc các ví dụ train độc lập. Chỉ xử lý yêu cầu thật dưới đây với CURRENT CONTEXT và lịch sử của yêu cầu thật; không dùng dữ liệu trong ví dụ làm tham chiếu.",
        }
    )
    return [messages[0], *demonstrations, *messages[1:]]


class FewShotBackend:
    def __init__(self, backend, bank, item, *, source_id, token_budget=2048):
        if token_budget <= 0 or not hasattr(backend, "tokenizer"):
            raise ValueError("Few-shot needs a tokenizer and a positive token budget")
        self.backend, self.bank, self.item = backend, bank, item
        self.source_id, self.token_budget = source_id, token_budget
        self.selected = None
        self.turns = []

    def __getattr__(self, name):
        return getattr(self.backend, name)

    def token_count(self, messages, tools):
        tokens = render_chat(
            self.backend.tokenizer,
            messages,
            tools=tools,
            tokenize=True,
            add_generation_prompt=True,
            return_dict=False,
        )
        if isinstance(tokens, Mapping):
            tokens = tokens["input_ids"]
        if not isinstance(tokens, list) or any(not isinstance(t, int) for t in tokens):
            raise ValueError("Tokenizer must expose a single flat token sequence")
        return len(tokens)

    def complete(self, messages, max_tokens, deadline, tools=None):
        base_tokens = self.token_count(messages, tools)
        limit = self.backend.context_limit - max_tokens

        def fits(examples):
            if time.monotonic() >= deadline:
                raise TimeoutError("Few-shot tokenization exceeded the sample deadline")
            tokens = self.token_count(inject(messages, examples), tools)
            return tokens <= limit and tokens - base_tokens <= self.token_budget, tokens

        if self.selected is None:
            allowed = {tool["function"]["name"] for tool in tools or []}
            selected = []
            for candidate in self.bank.candidates(self.item, allowed, self.source_id):
                valid, _ = fits([*selected, candidate])
                if valid:
                    selected.append(candidate)
                if len(selected) == 3:
                    break
            self.selected = selected if len(selected) >= 2 else []
        selected = list(self.selected)
        tokens = base_tokens
        while len(selected) >= 2:
            valid, tokens = fits(selected)
            if valid:
                break
            selected.pop()
        if len(selected) < 2:
            selected, tokens = [], base_tokens
        self.turns.append(
            {
                "source_ids": [x["id"] for x in selected],
                "examples": len(selected),
                "additional_tokens": tokens - base_tokens,
                "prompt_tokens": tokens,
            }
        )
        return self.backend.complete(
            inject(messages, selected),
            max_tokens=max_tokens,
            deadline=deadline,
            tools=tools,
        )

    def statistics(self):
        return {
            "bank": self.bank.pin,
            "token_budget": self.token_budget,
            "turns": self.turns,
        }

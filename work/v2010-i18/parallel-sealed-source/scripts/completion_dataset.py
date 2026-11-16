"""Pure-CPU P4 dataset adapter for already-rendered prompt/completion pairs.

Compatible with MLX tuner dataset.process() -> (token_ids, prompt_offset).
It never applies a second chat template or loads a model. Training still
requires the program's G3/P5 gates and the final controller selection.
"""

from __future__ import annotations

import json
from pathlib import Path


def completion_target_mask(prompt_offset, sequence_length, padded_length):
    """Boolean mask for causal target indices 1..padded_length-1.

    The exclusive sequence end is important: index sequence_length is already
    padding. This CPU reference must also be respected by the eventual loss.
    """
    if not all(type(v) is int for v in (prompt_offset, sequence_length, padded_length)):
        raise TypeError("Mask dimensions must be integers")
    if not 0 < prompt_offset < sequence_length <= padded_length:
        raise ValueError("Require prompt < complete sequence <= padded batch")
    return [
        prompt_offset <= index < sequence_length for index in range(1, padded_length)
    ]


class RawCompletionDataset:
    def __init__(self, rows, tokenizer, allowed_source_ids, max_seq_length=8192):
        if type(max_seq_length) is not int or max_seq_length < 2:
            raise ValueError("max_seq_length must be an integer >=2")
        self.tokenizer = tokenizer
        self.max_seq_length = max_seq_length
        self._rows = []
        self.dropped_long = 0
        self.dropped_long_by_input_mode = {}
        allowed = set(allowed_source_ids)
        seen = set()
        for row in rows:
            if row.get("source_id") not in allowed:
                raise ValueError(
                    "A trajectory source is outside its original-train subset"
                )
            if not isinstance(row.get("id"), str) or row["id"] in seen:
                raise ValueError("Missing or duplicate assistant-example ID")
            seen.add(row["id"])
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                if type(row.get(key)) is not int or row[key] <= 0:
                    raise ValueError("Positive token counts are required")
            if row["prompt_tokens"] + row["completion_tokens"] != row["total_tokens"]:
                raise ValueError("Inconsistent recorded token counts")
            if row["total_tokens"] > max_seq_length:
                self.dropped_long += 1
                mode = row.get("input_mode", "unknown")
                self.dropped_long_by_input_mode[mode] = (
                    self.dropped_long_by_input_mode.get(mode, 0) + 1
                )
                continue  # Never truncate a target or leave only prompt tokens.
            self._rows.append(row)
        self.source_examples = len(seen)

    def process(self, row):
        prompt, completion = row["prompt"], row["completion"]
        if not isinstance(prompt, str) or not isinstance(completion, str):
            raise TypeError("Expected rendered prompt/completion strings")
        prefix = self.tokenizer.encode(prompt, add_special_tokens=False)
        tokens = self.tokenizer.encode(prompt + completion, add_special_tokens=False)
        offset = len(prefix)
        if not 0 < offset < len(tokens) or tokens[:offset] != prefix:
            raise ValueError("Completion mask boundary is not an exact token prefix")
        actual = (offset, len(tokens) - offset, len(tokens))
        recorded = tuple(
            row[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
        )
        if actual != recorded:
            raise ValueError("Tokenizer differs from trajectory provenance/counts")
        if len(tokens) > self.max_seq_length:
            raise ValueError("Example exceeds sequence limit; do not silently truncate")
        return tokens, offset

    def __getitem__(self, index):
        return self._rows[index]

    def __len__(self):
        return len(self._rows)


def load_completion_dataset(
    path, tokenizer, prepared_path, original_path, partition, max_seq_length=8192
):
    if partition not in {"train", "train-heldout"}:
        raise ValueError("Loss data may only use train or train-heldout")
    prepared = json.loads(Path(prepared_path).read_text())
    original = json.loads(Path(original_path).read_text())
    if prepared["dataset_sha256"] != original["dataset_sha256"]:
        raise ValueError("Prepared/original dataset provenance differs")
    parts = prepared["partitions"]
    if set(parts) != {"train", "train-heldout"}:
        raise ValueError("Unexpected prepared training partitions")
    all_ids = parts["train"] + parts["train-heldout"]
    if len(all_ids) != len(set(all_ids)) or not set(all_ids) <= set(
        original["partitions"]["train"]
    ):
        raise ValueError("Prepared IDs overlap or include original dev/validation")
    with Path(path).open() as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    return RawCompletionDataset(rows, tokenizer, parts[partition], max_seq_length)

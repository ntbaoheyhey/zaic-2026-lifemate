"""Reject incomplete local tokenizer exports before a rehearsal starts."""

import json
from pathlib import Path


def validate_local_tokenizer(path):
    root = Path(path)
    for name in ("tokenizer.json", "tokenizer_config.json"):
        candidate = root / name
        if not candidate.is_file():
            raise ValueError(f"Incomplete tokenizer export: missing {name}")
        try:
            payload = json.loads(candidate.read_text())
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Incomplete tokenizer export: invalid {name}") from exc
        if not isinstance(payload, dict):
            raise TypeError(f"Invalid tokenizer object: {name}")
        if name == "tokenizer.json":
            model = payload.get("model")
            if not isinstance(model, dict):
                raise TypeError("Tokenizer model must be an object")
            if not model.get("vocab"):
                raise ValueError("Tokenizer export has no vocabulary")

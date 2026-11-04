"""Opt-in text entities from the current sample's initial environment (v8 R2).

The caller supplies only the initial environment and installed app names. No
labels, target state, transcripts, identifiers or values from other samples are
used. This is explicitly authorized input in the v8 research protocol.
"""

from __future__ import annotations

import re
import unicodedata

ENTITY_FIELDS = frozenset({"name", "title", "room", "location", "artist"})
EXCLUDED_FIELDS = frozenset(
    {"label", "labels", "final_state", "target", "transcript", "audio_text"}
)


def environment_entities(initial_environment, installed_apps):
    """Extract whole textual names; keep deterministic order and no state values."""
    if not isinstance(initial_environment, dict):
        raise TypeError("Initial environment must be an object")
    if not isinstance(installed_apps, (dict, list, tuple, set, frozenset)):
        raise TypeError("Expected the current sample's installed apps")
    found = {}

    def walk(value):
        if isinstance(value, list):
            for child in value:
                walk(child)
        elif isinstance(value, dict):
            for key in sorted(value):
                if key.startswith("_") or key in EXCLUDED_FIELDS:
                    continue
                child = value[key]
                if key in ENTITY_FIELDS and isinstance(child, str):
                    text = " ".join(unicodedata.normalize("NFC", child).split())
                    # No protocol delimiters or unbounded content in the prompt.
                    if (
                        text
                        and len(text) <= 160
                        and not re.search(r"[<>\x00-\x1f]", text)
                    ):
                        found.setdefault(text.casefold(), text)
                elif isinstance(child, (dict, list)):
                    walk(child)

    for app in sorted(installed_apps):
        if not app.startswith("_") and app not in EXCLUDED_FIELDS:
            walk(initial_environment.get(app, {}))
    return list(found.values())


def asr_environment_context(initial_environment, installed_apps, tokenizer, budget=200):
    """Fit a deterministic list of whole entities into the ASR tokenizer budget."""
    return pack_entity_context(
        environment_entities(initial_environment, installed_apps), tokenizer, budget
    )


def pack_entity_context(entities, tokenizer, budget=200):
    """Token-budget a pre-extracted list without looking at any reference text."""
    if type(budget) is not int or not 1 <= budget <= 200:
        raise ValueError("ASR environment context requires a budget of 1–200 tokens")
    selected = []
    for name in entities:
        candidate = "; ".join([*selected, name])
        if len(tokenizer.encode(candidate, add_special_tokens=False)) <= budget:
            selected.append(name)
    return "; ".join(selected)

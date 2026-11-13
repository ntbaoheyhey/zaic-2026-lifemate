"""Default-off choice between cached ASR outputs using current runtime context."""

from __future__ import annotations

from asr_slot_audit import NUMBER_WORDS
from c_asr_common import distance, normalized_text

POLARITY = frozenset({"không", "chưa", "đừng", "chẳng", "thôi", "nữa"})


def supported_entities(tokens, entities):
    supported = set()
    for entity in entities:
        target = tuple(normalized_text(entity).split())
        if not 2 <= len(target) <= 6 or any(c.isdigit() for c in entity):
            continue
        if any(
            tuple(tokens[i : i + len(target)]) == target for i in range(len(tokens))
        ):
            supported.add(target)
    return supported


def fusion_context(primary, secondary, context, *, enabled=False):
    """Choose an intact ASR hypothesis; never synthesize text or consult labels."""
    if not enabled or not secondary.strip() or primary == secondary:
        return primary, []
    if not primary.strip():
        return secondary, [{"reason": "empty_primary_fallback"}]
    left, right = normalized_text(primary).split(), normalized_text(secondary).split()
    numbers = lambda tokens: [
        t for t in tokens if t in NUMBER_WORDS or any(c.isdigit() for c in t)
    ]
    polarity = lambda tokens: [t for t in tokens if t in POLARITY]
    if numbers(left) != numbers(right) or polarity(left) != polarity(right):
        return primary, []
    edits = distance(left, right)
    if edits > 4 or edits / max(1, len(left), len(right)) > 0.25:
        return primary, []
    before = supported_entities(left, context["entities"])
    after = supported_entities(right, context["entities"])
    if not before <= after or len(after - before) != 1:
        return primary, []
    return secondary, [{"reason": "one_new_runtime_entity", "word_edits": edits}]

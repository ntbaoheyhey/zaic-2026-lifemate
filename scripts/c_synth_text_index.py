"""Exact candidate pruning for the existing 0.8-token/0.9-text duplicate rule."""

from __future__ import annotations

import difflib
from collections import defaultdict


class NearTextIndex:
    """Inputs are already normalized by the shared synthetic format library."""

    def __init__(self, texts=()):
        self.values = {}
        self.buckets = defaultdict(set)
        for text in texts:
            self.add(text)

    def add(self, text):
        tokens = set(text.split())
        self.values[text] = tokens
        for token in tokens:
            self.buckets[token].add(text)

    def duplicate(self, text):
        if text in self.values:
            return "EXACT"
        tokens = set(text.split())
        # Jaccard >=4/5 permits omitting at most floor(len(tokens)/5)
        # query tokens. Any such match must contain at least one member of
        # a set one token larger. Choosing rare members reduces candidates
        # without changing the original decision or either threshold.
        probes = sorted(tokens, key=lambda t: len(self.buckets.get(t, ())))[
            : len(tokens) // 5 + 1
        ]
        candidates = set().union(*(self.buckets.get(t, ()) for t in probes))
        for other in candidates:
            old = self.values[other]
            if (
                len(tokens & old) / max(1, len(tokens | old)) >= 0.8
                and difflib.SequenceMatcher(None, text, other).ratio() >= 0.90
            ):
                return "NEAR"
        return None

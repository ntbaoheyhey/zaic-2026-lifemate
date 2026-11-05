"""Render frozen BM25 demonstrations in reverse, after unchanged token fitting.

Opt-in research14 screen, queued after P2/P3/P4/MMR. The parent backend
retains selection and truncation priority; only the final prompt order changes.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

from l10_dynamic_fewshot import DynamicBank

from lifemate.fewshot import FewShotBackend, inject


class ReverseBank(DynamicBank):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pin.update(
            v11_policy="bm25_reverse",
            render_order="reverse_after_original_priority_truncation",
            policy_source_sha256=hashlib.sha256(
                Path(__file__).read_bytes()
            ).hexdigest(),
        )


class _RenderProxy:
    def __init__(self, backend, owner, messages):
        self.backend, self.owner, self.messages = backend, owner, messages

    def __getattr__(self, name):
        return getattr(self.backend, name)

    def complete(self, messages, max_tokens, deadline, tools=None):
        turn = self.owner.turns[-1]
        lookup = {row["id"]: row for row in self.owner.selected}
        selected = [lookup[source_id] for source_id in turn["source_ids"]]
        if messages != inject(self.messages, selected):
            raise ValueError("Parent prompt differs from recorded selection")
        rendered = inject(self.messages, list(reversed(selected)))
        tokens = self.owner.token_count(rendered, tools)
        if tokens != turn["prompt_tokens"]:
            raise ValueError("Reverse rendering changed the frozen token count")
        if time.monotonic() >= deadline:
            raise TimeoutError("Reverse rendering exceeded sample deadline")
        turn["rendered_source_ids"] = list(reversed(turn["source_ids"]))
        turn["rendered_prompt_tokens"] = tokens
        return self.backend.complete(
            rendered, max_tokens=max_tokens, deadline=deadline, tools=tools
        )


class ReverseBackend(FewShotBackend):
    def complete(self, messages, max_tokens, deadline, tools=None):
        original = self.backend
        self.backend = _RenderProxy(original, self, messages)
        try:
            return super().complete(messages, max_tokens, deadline, tools)
        finally:
            self.backend = original


if __name__ == "__main__":
    import lifemate.fewshot
    from lifemate.cli import main

    lifemate.fewshot.FewShotBank = ReverseBank
    lifemate.fewshot.FewShotBackend = ReverseBackend
    main()

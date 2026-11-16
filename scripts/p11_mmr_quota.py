"""Opt-in frozen MMR0.7 plus max-one-empty demonstration screen.

Implements research12's train-heldout selector without tunable parameters.
Agent screening is queued after the mandatory P2/P3/P4 experiments.
"""

from __future__ import annotations

import collections
import hashlib
import math
from pathlib import Path

from l10_dynamic_fewshot import DynamicBank, terms


class MMRQuotaBank(DynamicBank):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.norms = {
            key: math.sqrt(sum(value * value for value in doc.values()))
            for key, doc in self.docs.items()
        }
        self.pin.update(
            v11_policy="mmr_quota",
            mmr_lambda=0.7,
            quota_max_empty=1,
            policy_source_sha256=hashlib.sha256(
                Path(__file__).read_bytes()
            ).hexdigest(),
        )

    def candidates(self, item, allowed_tools, source_id):
        original = super().candidates(item, allowed_tools, source_id)
        if not original:
            return []
        history = [x["text"] for x in item.get("history", []) if x["role"] == "user"]
        query = collections.Counter(
            terms(" ".join([item["request"]] * 2 + history[-2:]))
        )
        scores = {row["id"]: self.score(query, row) for row in original}
        maximum = max(scores.values()) or 1
        order = {row["id"]: index for index, row in enumerate(original)}
        ranked, remaining = [original[0]], list(original[1:])

        def cosine(a, b):
            da, db = self.docs[a["id"]], self.docs[b["id"]]
            return sum(value * db.get(term, 0) for term, value in da.items()) / max(
                self.norms[a["id"]] * self.norms[b["id"]], 1e-15
            )

        while remaining:
            def key(row):
                value = 0.7 * scores[row["id"]] / maximum - 0.3 * max(
                    cosine(row, chosen) for chosen in ranked
                )
                return -value, order[row["id"]]

            chosen = min(remaining, key=key)
            ranked.append(chosen)
            remaining.remove(chosen)

        # Filter AFTER reranking: removing empties earlier changes the frozen MMR.
        # Apply before token fitting so skipping a long demo cannot violate quota.
        result, empty_seen = [], False
        for row in ranked:
            if not row["actual_calls"]:
                if empty_seen:
                    continue
                empty_seen = True
            result.append(row)
        return result


if __name__ == "__main__":
    import lifemate.fewshot
    from lifemate.cli import main

    lifemate.fewshot.FewShotBank = MMRQuotaBank
    main()

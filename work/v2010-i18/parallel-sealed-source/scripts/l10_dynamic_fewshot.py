"""L4 screen: BM25 retrieval over the existing verified train-only E5 bank.

This opt-in experiment keeps the controller, model and token budget unchanged.
Run as this script followed by the ordinary lifemate CLI arguments.
"""

from __future__ import annotations

import collections
import hashlib
import math
import re
import unicodedata
from pathlib import Path

from lifemate.fewshot import FewShotBank


def terms(text):
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).lower())


def example_text(row):
    # Exclude synthetic demo context, tool responses, labels and assistant text.
    return " ".join(
        message.get("content", "")
        for message in row["messages"]
        if message["role"] == "user"
        and not message.get("content", "").startswith("Ví dụ train độc lập;")
    )


class DynamicBank(FewShotBank):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.docs = {
            row["id"]: collections.Counter(terms(example_text(row)))
            for row in self.examples
        }
        self.df = collections.Counter(
            token for doc in self.docs.values() for token in doc
        )
        self.avglen = sum(sum(doc.values()) for doc in self.docs.values()) / max(
            len(self.docs), 1
        )
        self.pin.update(
            retrieval="bm25_request_history_v1",
            retrieval_source_sha256=hashlib.sha256(
                Path(__file__).read_bytes()
            ).hexdigest(),
            bm25_k1=1.2,
            bm25_b=0.75,
            request_weight=2,
            history_user_turns=2,
        )

    def score(self, query, row):
        doc = self.docs[row["id"]]
        length = sum(doc.values())
        norm = 1.2 * (0.25 + 0.75 * length / max(self.avglen, 1))
        return sum(
            count
            * math.log(
                1 + (len(self.docs) - self.df[token] + 0.5) / (self.df[token] + 0.5)
            )
            * (doc[token] * 2.2 / (doc[token] + norm))
            for token, count in query.items()
            if doc[token]
        )

    def candidates(self, item, allowed_tools, source_id):
        apps = set(item["context"]["installed_apps"])
        history = [x["text"] for x in item.get("history", []) if x["role"] == "user"]
        query = collections.Counter(
            terms(" ".join([item["request"]] * 2 + history[-2:]))
        )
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
                -self.score(query, row),
                -len(apps & set(row["apps"])),
                len(set(row["apps"]) - apps),
                row["reference_tokens"],
                row["id"],
            ),
        )[:32]


if __name__ == "__main__":
    import lifemate.fewshot
    from lifemate.cli import main

    lifemate.fewshot.FewShotBank = DynamicBank
    main()

"""Opt-in v11 retrieval screens; no change to the default E5 controller.

Quota is enforced on every candidate that can reach the token-budget selector.
The empty exception is calibrated only on a disjoint original-train holdout.
"""

from __future__ import annotations

import argparse
import collections
import functools
import hashlib
import json
import math
import time
from pathlib import Path

from l10_dynamic_fewshot import DynamicBank, terms

from lifemate.fewshot import FewShotBackend, FewShotBank, inject


def query_terms(item):
    history = [x["text"] for x in item.get("history", []) if x["role"] == "user"]
    return collections.Counter(terms(" ".join([item["request"]] * 2 + history[-2:])))


def choose_threshold(observations, minimum_support=5, minimum_precision=0.9):
    """Largest accepted holdout support; no supported cutoff disables exception."""
    scored = [x for x in observations if x["nearest_empty"]]
    accepted = []
    for threshold in sorted({x["score"] for x in scored if x["score"] > 0}):
        hits = [x for x in scored if x["score"] >= threshold]
        precision = sum(x["gold_empty"] for x in hits) / len(hits)
        if len(hits) >= minimum_support and precision >= minimum_precision:
            accepted.append((len(hits), precision, threshold))
    if not accepted:
        return {"threshold": None, "support": 0, "precision": None}
    support, precision, threshold = max(accepted)
    return {"threshold": threshold, "support": support, "precision": precision}


class PolicyBank(DynamicBank):
    def __init__(self, *args, policy, calibration=None, **kwargs):
        super().__init__(*args, **kwargs)
        if policy not in {"quota", "anchor"}:
            raise ValueError("Unknown v11 retrieval policy")
        self.policy, self.empty_threshold = policy, None
        if policy == "quota":
            if calibration is None:
                raise ValueError("Quota needs an audited train-heldout calibration")
            config = json.loads(Path(calibration).read_text())
            if (
                set(config)
                != {
                    "partition",
                    "excluded_source_ids",
                    "bank_pin",
                    "minimum_support",
                    "minimum_precision",
                    "selected",
                }
                or config["partition"] != "train-heldout"
                or config["bank_pin"] != self.pin
                or config["minimum_support"] != 5
                or config["minimum_precision"] != 0.9
            ):
                raise ValueError("Calibration provenance/policy differs")
            self.empty_threshold = config["selected"]["threshold"]
            if self.empty_threshold is not None and (
                not math.isfinite(self.empty_threshold) or self.empty_threshold <= 0
            ):
                raise ValueError("Invalid empty exception threshold")
            if set(config["excluded_source_ids"]) & {
                row["id"] for row in self.examples
            }:
                raise ValueError("Calibration holdout overlaps demonstration bank")
            self.pin["calibration_sha256"] = hashlib.sha256(
                Path(calibration).read_bytes()
            ).hexdigest()
        self.pin.update(
            v11_policy=policy,
            policy_source_sha256=hashlib.sha256(
                Path(__file__).read_bytes()
            ).hexdigest(),
        )

    def candidates(self, item, allowed_tools, source_id):
        ranked = super().candidates(item, allowed_tools, source_id)
        if self.policy != "quota" or not ranked:
            return ranked
        confident_empty = (
            not ranked[0]["actual_calls"]
            and self.empty_threshold is not None
            and self.score(query_terms(item), ranked[0]) >= self.empty_threshold
        )
        if confident_empty:
            return ranked
        result, empty_seen = [], False
        for row in ranked:
            if not row["actual_calls"]:
                if empty_seen:
                    continue
                empty_seen = True
            result.append(row)
        return result


class PolicyBackend(FewShotBackend):
    def complete(self, messages, max_tokens, deadline, tools=None):
        if self.selected is None and self.bank.policy == "anchor":
            allowed = {tool["function"]["name"] for tool in tools or []}
            ranked = self.bank.candidates(self.item, allowed, self.source_id)
            anchors = FewShotBank.candidates(
                self.bank, self.item, allowed, self.source_id
            )
            base = self.token_count(messages, tools)

            def fits(rows):
                if time.monotonic() >= deadline:
                    raise TimeoutError("Anchor selection exceeded sample deadline")
                count = self.token_count(inject(messages, rows), tools)
                return (
                    count - base <= self.token_budget
                    and count + max_tokens <= self.backend.context_limit
                )

            self.selected = []
            for anchor in anchors:
                if not fits([anchor]):
                    continue
                selected = [anchor]
                for candidate in ranked:
                    if candidate["id"] != anchor["id"] and fits([*selected, candidate]):
                        selected.append(candidate)
                    if len(selected) == 3:
                        break
                if len(selected) >= 2:
                    self.selected = selected
                    break
        return super().complete(messages, max_tokens, deadline, tools)


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "--retrieval-policy", choices=["quota", "anchor"], required=True
    )
    parser.add_argument("--retrieval-calibration", type=Path)
    args, remainder = parser.parse_known_args()
    import sys

    import lifemate.fewshot
    from lifemate.cli import main as cli_main

    lifemate.fewshot.FewShotBank = functools.partial(
        PolicyBank, policy=args.retrieval_policy, calibration=args.retrieval_calibration
    )
    lifemate.fewshot.FewShotBackend = PolicyBackend
    sys.argv = [sys.argv[0], *remainder]
    cli_main()


if __name__ == "__main__":
    main()

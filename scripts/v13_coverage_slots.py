"""T028 local occurrence manifests: reuse original bytes, never copy targets."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from multi_epoch_plan import build_plan
from train_lora_cuda import lr_at


def sha(value):
    return hashlib.sha256(value).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def index_corpus(path, eligible, proofs):
    """Reference complete JSONL line bytes and already accepted token proofs."""
    result, seen, offset = [], set(), 0
    with Path(path).open("rb") as source:
        for index, raw in enumerate(source):
            row = json.loads(raw)
            ident, sid = row["id"], row["source_id"]
            if ident in seen or sid not in eligible:
                raise ValueError("Duplicate row or excluded source")
            seen.add(ident)
            proof = proofs[ident]
            if (
                row["input_mode"] not in {"gold", "asr"}
                or type(row["terminal"]) is not bool
                or row["prompt_tokens"] + row["completion_tokens"]
                != row["total_tokens"]
                or not 0 < row["total_tokens"] <= 16384
                or row["completion_tokens"] <= 0
            ):
                raise ValueError("Invalid row mode, length or completion")
            actual = {
                "prompt_sha256": sha(row["prompt"].encode()),
                "completion_sha256": sha(row["completion"].encode()),
                "prompt_tokens": row["prompt_tokens"],
                "completion_tokens": row["completion_tokens"],
                "total_tokens": row["total_tokens"],
            }
            if any(proof[k] != v for k, v in actual.items()):
                raise ValueError("Existing token proof differs")
            demonstrations = proof["demonstration_sources"]
            if sid in demonstrations or not set(demonstrations) <= set(eligible):
                raise ValueError("Self-source or excluded-source demonstration")
            result.append(
                {
                    "row": index,
                    "byte_offset": offset,
                    "byte_length": len(raw),
                    "row_sha256": sha(raw),
                    "row_id": ident,
                    "source_id": sid,
                    "input_mode": row["input_mode"],
                    "terminal": row["terminal"],
                    **actual,
                    "proof_sha256": sha(canonical(proof).encode()),
                    "demonstration_sources": demonstrations,
                }
            )
            offset += len(raw)
    if set(proofs) != seen:
        raise ValueError("Token proof membership differs")
    return result


def paired_slots(prefix, complete, repeats, eligible):
    """Only planner occurrence IDs differ; original source/row identity is intact."""
    if (
        len(complete) != len(prefix) + repeats
        or complete[: len(prefix)] != prefix
        or len({r["row_id"] for r in prefix}) != len(prefix)
        or len({r["row_id"] for r in complete}) != len(complete)
        or any(r["source_id"] not in eligible for r in complete)
        or any(r["input_mode"] != "gold" for r in complete[len(prefix) :])
    ):
        raise ValueError("Exact eligible prefix and new gold suffix required")
    candidates = [r for r in prefix if r["input_mode"] == "gold"]
    ranked = sorted(
        candidates,
        key=lambda r: (sha(("t028-repeat:" + r["row_id"]).encode()), r["row_id"]),
    )
    selected = ranked[:repeats]
    if len(selected) != repeats or repeats < 1:
        raise ValueError("Insufficient distinct original gold repeats")
    arms = {}
    for arm, records in (
        ("repeat-control", prefix + selected),
        ("complete-coverage", complete),
    ):
        slots = []
        for index, record in enumerate(records):
            repeated = arm == "repeat-control" and index >= len(prefix)
            slots.append(
                {
                    **record,
                    "slot": index,
                    "id": f"slot:{index}",
                    "occurrence": ("repeat:" if repeated else "original:")
                    + record["row_id"],
                    "corpus": "historical" if arm == "repeat-control" else "complete",
                }
            )
        if len({r["occurrence"] for r in slots}) != len(slots):
            raise ValueError("Occurrence identities collide")
        arms[arm] = slots
    return arms, [
        {
            "rank": i,
            "row_id": r["row_id"],
            "source_id": r["source_id"],
            "row": r["row"],
            "row_sha256": r["row_sha256"],
            "selection_sha256": sha(("t028-repeat:" + r["row_id"]).encode()),
        }
        for i, r in enumerate(selected)
    ]


def paired_plans(arms, pins):
    plans = {
        arm: build_plan(
            [{"id": r["id"], "source_id": r["source_id"]} for r in slots],
            epochs=1,
            accumulation=8,
            seed=2026,
            peak_lr=1e-4,
            pins={**pins, "data": sha(canonical(slots).encode())},
        )
        for arm, slots in arms.items()
    }
    a, b = plans.values()
    if (a.example_ids, a.orders, a.total_groups) != (
        b.example_ids,
        b.orders,
        b.total_groups,
    ):
        raise ValueError("Paired slot order or optimizer budget differs")
    schedule = [
        {
            "group": i,
            "slots": list(a.orders[0][i * 8 : (i + 1) * 8]),
            "lr": lr_at(i, a.total_groups, a.peak_lr),
        }
        for i in range(a.total_groups)
    ]
    return plans, schedule


def exposure(slots):
    return {
        "slots": len(slots),
        "sources": len({r["source_id"] for r in slots}),
        "mode_counts": dict(Counter(r["input_mode"] for r in slots)),
        "target_tokens": sum(r["completion_tokens"] for r in slots),
        "prompt_tokens": sum(r["prompt_tokens"] for r in slots),
        "length_histograms": {
            k: dict(sorted(Counter(r[k] for r in slots).items()))
            for k in ("prompt_tokens", "completion_tokens", "total_tokens")
        },
        "source_exposure": dict(sorted(Counter(r["source_id"] for r in slots).items())),
        "terminal_exposure": dict(
            sorted(Counter(r["source_id"] for r in slots if r["terminal"]).items())
        ),
        "terminal_mode_counts": dict(
            Counter(r["input_mode"] for r in slots if r["terminal"])
        ),
    }

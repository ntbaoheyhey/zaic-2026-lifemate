"""Pure CPU plans for future trainers; this module never executes training.

Each accumulation group is consumed once, even when AMP skips its update,
matching train_lora_cuda.py. LR advances only on successful optimizer updates.
This is not the P2 retry-on-skip policy. A later approved trainer integration
must save optimizer/scaler/RNG state together with the cursor at group boundaries.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
from dataclasses import asdict, dataclass


def _sha(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


@dataclass(frozen=True)
class TrainingPlan:
    example_ids: tuple[str, ...]
    source_ids: tuple[str, ...]
    pins: tuple[tuple[str, str], ...]
    epochs: int
    accumulation: int
    seed: int
    peak_lr: float
    lr_implementation: str
    orders: tuple[tuple[int, ...], ...]

    @property
    def groups_per_epoch(self):
        return (len(self.example_ids) + self.accumulation - 1) // self.accumulation

    @property
    def total_groups(self):
        return self.epochs * self.groups_per_epoch

    def to_dict(self):
        return {
            "version": 1,
            "example_ids": list(self.example_ids),
            "source_ids": list(self.source_ids),
            "pins": dict(self.pins),
            "epochs": self.epochs,
            "accumulation": self.accumulation,
            "seed": self.seed,
            "peak_lr": self.peak_lr,
            "lr_implementation": self.lr_implementation,
            "orders": [list(order) for order in self.orders],
            "epoch_order_policy": "fresh-range-random.Random(seed+epoch).shuffle-v1",
            "lr_policy": "successful-update-linear5percent-cosine-v1",
            "lr_horizon": self.total_groups,
            "amp_skip_policy": "consume-group-count-skip-v1",
            "boundary_policy": "flush-short-group-next-epoch-position-zero-v1",
        }

    @property
    def sha256(self):
        return _sha(self.to_dict())


def build_plan(
    examples, *, epochs, accumulation, seed, peak_lr, pins, lr_implementation="cuda"
):
    """Freeze IDs, provenance, every epoch order and the complete LR horizon.

    Pins must include SHA256 identities for data, code and render. The caller
    verifies the actual files; these identities are not inferred from examples.
    No labels, model objects or tensor state are accepted or emitted.
    """
    if not all(_integer(v, 1) for v in (epochs, accumulation)) or not _integer(seed):
        raise ValueError(
            "Positive integer epochs/accumulation and integer seed required"
        )
    if type(peak_lr) not in (int, float) or not math.isfinite(peak_lr) or peak_lr <= 0:
        raise ValueError("Positive finite learning rate required")
    if not isinstance(lr_implementation, str) or lr_implementation not in {
        "cuda",
        "mlx",
    }:
        raise ValueError("Select the exact legacy CUDA or MLX LR arithmetic")
    rows = list(examples)
    if not rows or any(set(row) != {"id", "source_id"} for row in rows):
        raise ValueError("Supply only nonempty example/source ID records")
    ids, sources = (
        tuple(row["id"] for row in rows),
        tuple(row["source_id"] for row in rows),
    )
    if any(not isinstance(v, str) or not v for v in (*ids, *sources)) or len(
        set(ids)
    ) != len(ids):
        raise ValueError("Unique nonempty example IDs and complete source IDs required")
    if not isinstance(pins, dict) or not {"data", "code", "render"} <= pins.keys():
        raise ValueError("Data/code/render SHA256 pins required")
    if any(
        not isinstance(k, str)
        or not k
        or not isinstance(v, str)
        or not re.fullmatch(r"[0-9a-f]{64}", v)
        for k, v in pins.items()
    ):
        raise ValueError("Every provenance pin must be a lowercase SHA256")
    orders = []
    for epoch in range(epochs):
        order = list(range(len(ids)))
        random.Random(seed + epoch).shuffle(order)
        orders.append(tuple(order))
    return TrainingPlan(
        ids,
        sources,
        tuple(sorted(pins.items())),
        epochs,
        accumulation,
        seed,
        float(peak_lr),
        lr_implementation,
        tuple(orders),
    )


def restore_plan(document):
    """Read a serialized plan without silently upgrading its policy or horizon."""
    try:
        ids, sources = document["example_ids"], document["source_ids"]
        if len(ids) != len(sources):
            raise ValueError("Missing source identity")
        plan = build_plan(
            [
                {"id": ident, "source_id": sid}
                for ident, sid in zip(ids, sources, strict=True)
            ],
            **{
                k: document[k]
                for k in (
                    "epochs",
                    "accumulation",
                    "seed",
                    "peak_lr",
                    "pins",
                    "lr_implementation",
                )
            },
        )
        if _sha(document) != plan.sha256:
            raise ValueError("Plan version, order, policy or horizon differs")
        return plan
    except (KeyError, TypeError) as exc:
        raise ValueError("Invalid multi-epoch plan") from exc


@dataclass(frozen=True)
class Cursor:
    plan_sha256: str
    epoch: int = 0
    position: int = 0
    attempted_updates: int = 0
    successful_updates: int = 0
    skipped_updates: int = 0

    def to_dict(self):
        return asdict(self)


def initial_cursor(plan):
    return Cursor(plan.sha256)


def restore_cursor(plan, document):
    """Reject legacy cursors and changed plans; no optimizer state is inferred."""
    if not isinstance(document, dict) or set(document) != set(
        Cursor.__dataclass_fields__
    ):
        raise ValueError("Every explicit plan-bound cursor field is required")
    try:
        cursor = Cursor(**document)
    except (TypeError, KeyError) as exc:
        raise ValueError("Explicit plan-bound cursor required") from exc
    counters = (
        cursor.epoch,
        cursor.position,
        cursor.attempted_updates,
        cursor.successful_updates,
        cursor.skipped_updates,
    )
    if (
        cursor.plan_sha256 != plan.sha256
        or not all(_integer(v) for v in counters)
        or cursor.attempted_updates > plan.total_groups
        or cursor.successful_updates + cursor.skipped_updates
        != cursor.attempted_updates
    ):
        raise ValueError("Plan identity or optimizer accounting differs")
    epoch, group = divmod(cursor.attempted_updates, plan.groups_per_epoch)
    if (cursor.epoch, cursor.position) != (epoch, group * plan.accumulation):
        raise ValueError("Cursor is not a canonical accumulation boundary")
    return cursor


@dataclass(frozen=True)
class UpdateGroup:
    epoch: int
    begin: int
    end: int
    indices: tuple[int, ...]
    attempt: int
    optimizer_step: int
    learning_rate: float


def next_group(plan, cursor):
    """Return the next whole group, or None at the exact completed-plan boundary."""
    cursor = restore_cursor(plan, cursor.to_dict())
    if cursor.attempted_updates == plan.total_groups:
        return None
    begin = cursor.position
    end = min(begin + plan.accumulation, len(plan.example_ids))
    step, total, peak = cursor.successful_updates, plan.total_groups, plan.peak_lr
    warmup = max(1, math.ceil(total * 0.05))
    if step < warmup:
        lr = peak * (step + 1) / warmup
    elif plan.lr_implementation == "mlx":
        position = (step - warmup) / max(1, total - warmup - 1)
        lr = peak * 0.5 * (1 + math.cos(math.pi * position))
    else:
        lr = (
            peak
            * 0.5
            * (1 + math.cos(math.pi * (step - warmup) / max(1, total - warmup - 1)))
        )
    return UpdateGroup(
        cursor.epoch,
        begin,
        end,
        plan.orders[cursor.epoch][begin:end],
        cursor.attempted_updates,
        step,
        lr,
    )


def advance(plan, cursor, *, optimizer_applied):
    """Consume one group after the caller records whether AMP applied its update."""
    if type(optimizer_applied) is not bool or next_group(plan, cursor) is None:
        raise ValueError("An explicit optimizer outcome and unfinished group required")
    attempts = cursor.attempted_updates + 1
    epoch, group = divmod(attempts, plan.groups_per_epoch)
    return Cursor(
        plan.sha256,
        epoch,
        group * plan.accumulation,
        attempts,
        cursor.successful_updates + int(optimizer_applied),
        cursor.skipped_updates + int(not optimizer_applied),
    )

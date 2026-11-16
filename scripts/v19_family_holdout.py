"""Freeze primitive U2 template families before model evaluation or R2 mixing."""

from __future__ import annotations

import hashlib
from collections import defaultdict


def families(task):
    return set(task["template_id"].split("+"))


def family_partition(templates):
    by_app = defaultdict(set)
    for task in templates:
        if len(families(task)) != 1:
            raise ValueError("Partition primitive blueprints, not composed tasks")
        by_app[task["app"]].add(task["template_id"])
    if len(by_app) != 11:
        raise ValueError("Require all eleven app families")
    train, heldout = [], []
    for app, names in sorted(by_app.items()):
        ranked = sorted(
            names,
            key=lambda name: hashlib.sha256(
                ("v193-family-heldout:" + app + ":" + name).encode()
            ).hexdigest(),
        )
        count = max(1, round(len(ranked) * 0.2))
        if count >= len(ranked):
            raise ValueError("Every app needs both train and heldout families")
        heldout.extend(ranked[:count])
        train.extend(ranked[count:])
    return {
        "seed": "v193-family-heldout",
        "method": "lowest SHA256(seed:app:family);round20percent,min1perapp",
        "train_families": sorted(train),
        "heldout_families": sorted(heldout),
        "by_app": {k: sorted(v) for k, v in sorted(by_app.items())},
    }


def partition_tasks(tasks, partition):
    """A composite touching any heldout primitive is excluded in its entirety."""
    train = set(partition["train_families"])
    heldout = set(partition["heldout_families"])
    if not train or not heldout or train & heldout:
        raise ValueError("Invalid family partition")
    ids = [t["id"] for t in tasks]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate candidate task")
    kept, excluded = [], []
    for task in tasks:
        actual = families(task)
        if not actual or actual - (train | heldout):
            raise ValueError("Unregistered primitive family")
        if task.get("purpose") == "heldout_never_train" or actual & heldout:
            excluded.append(task)
        else:
            kept.append(task)
    return kept, excluded

"""Explicit, nonshipping full-public qualification controls for the release."""

import hashlib
import json
import os


def ids_sha256(rows):
    return hashlib.sha256("\n".join(row["id"] for row in rows).encode()).hexdigest()


def panel_contract(rows):
    if len(rows) != 634 or len({row["id"] for row in rows}) != 634:
        raise ValueError("Qualification requires 634 distinct ordered public rows")
    return {
        "format": "v24-public634",
        "split": "public_test",
        "samples": 634,
        "ids_sha256": ids_sha256(rows),
        "rows_sha256": hashlib.sha256(
            json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest(),
        "shards": [
            {"index": index, "start": start, "samples": 317,
             "ids_sha256": ids_sha256(rows[start:start + 317])}
            for index, start in enumerate((0, 317))
        ],
    }


def select_panel(rows, release, split, limit, shard):
    if split != "public_test" or limit is not None:
        raise ValueError("Public634 qualification forbids another split or a prefix limit")
    expected = panel_contract(rows)
    if release.get("qualification_panel") != expected:
        raise ValueError("Complete ordered public panel differs from its frozen contract")
    if shard is None:
        return rows
    if type(shard) is not int or shard not in (0, 1):
        raise ValueError("Qualification shard must be 0 or 1")
    return rows[shard * 317:(shard + 1) * 317]


def execution_policy(*, qualification_only=False, qualification_watchdog=30,
                     qualification_shard=None, cpu_smoke=False, cpu_watchdog=7200):
    if type(qualification_watchdog) is not int or qualification_watchdog not in (30, 50):
        raise ValueError("Qualification watchdog must be 30 or 50 seconds")
    if qualification_shard is not None and (
        type(qualification_shard) is not int or qualification_shard not in (0, 1)
    ):
        raise ValueError("Qualification shard must be 0 or 1")
    if not qualification_only and (qualification_watchdog != 30 or qualification_shard is not None):
        raise ValueError("Qualification overrides require explicit qualification mode")
    if cpu_smoke and qualification_only:
        raise ValueError("CPU smoke cannot establish CUDA qualification")
    if cpu_smoke:
        return cpu_watchdog, cpu_watchdog - 30
    if qualification_only and qualification_watchdog == 50:
        return 50, 0
    return 30, 27


def notebook_options():
    """Default notebook uses production settings; qualification is explicitly opt-in."""
    raw = os.environ.get("LIFEMATE_QUALIFICATION_OPTIONS_JSON")
    if raw is None:
        return {}
    options = json.loads(raw)
    if (not isinstance(options, dict)
            or set(options) - {"qualification_only", "qualification_watchdog", "qualification_shard"}
            or options.get("qualification_only") is not True):
        raise ValueError("Notebook overrides require explicit qualification options only")
    execution_policy(**options)
    return options

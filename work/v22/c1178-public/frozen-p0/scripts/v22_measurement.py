"""Report primary A152@50 and the history-compatible 30-second approximation."""

from __future__ import annotations


def at_budget(panel, seconds):
    details = panel["details"]
    if not panel["complete"]:
        raise ValueError("A measurement requires the complete registered panel")
    total = sum(
        row["score_with_recorded_timeouts"]
        for row in details
        if row["elapsed_seconds"] is not None and row["elapsed_seconds"] <= seconds
    )
    return {
        "value": 100 * total / len(details),
        "timeouts": sum(
            row["timed_out"]
            or row["elapsed_seconds"] is None
            or row["elapsed_seconds"] > seconds
            for row in details
        ),
        "execution_errors": panel["execution_errors"],
        "samples": len(details),
        "watchdog": seconds,
    }

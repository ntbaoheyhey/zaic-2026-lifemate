"""Train-only proxy scorer. Tokenization and optional-arg semantics need BTC verification."""

from __future__ import annotations

import collections
import copy
import json
import unicodedata


def token_f1(a, b):
    if not isinstance(a, str) or not isinstance(b, str):
        return 0.0

    def tokens(s):
        return collections.Counter(unicodedata.normalize("NFC", s).lower().split())

    x, y = tokens(a), tokens(b)
    if not x or not y:
        return float(x == y)
    overlap = sum((x & y).values())
    return 2 * overlap / (sum(x.values()) + sum(y.values()))


def call_matches(pred, gold, catalog):
    if pred.get("name") != gold.get("name"):
        return False
    p, g = pred.get("arguments", {}), gold.get("arguments", {})
    if not isinstance(p, dict) or not isinstance(g, dict) or set(p) != set(g):
        return False
    props = catalog.get(gold["name"], {}).get("parameters", {}).get("properties", {})
    for key in g:
        if props.get(key, {}).get("x-match") == "fuzzy":
            if token_f1(p[key], g[key]) <= 0.6:
                return False
        elif json.dumps(p[key], sort_keys=True, ensure_ascii=False) != json.dumps(
            g[key], sort_keys=True, ensure_ascii=False
        ):
            return False
    return True


def maximum_matches(pred, gold, catalog):
    edges = [
        [j for j, g in enumerate(gold) if call_matches(p, g, catalog)] for p in pred
    ]
    owners = {}

    def augment(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in owners or augment(owners[j], seen):
                owners[j] = i
                return True
        return False

    return sum(augment(i, set()) for i in range(len(pred)))


def score_calls(pred, gold, catalog, state_matches):
    if not gold:
        return float(not pred)
    m = maximum_matches(pred, gold, catalog)
    return 2 * m / (len(pred) + len(gold)) if state_matches and m else 0.0


def evaluate_train(rows, predictions, catalog, runtime, root, traces=None):
    by_id = {r["id"]: r for r in predictions}
    expected_ids = {r["id"] for r in rows}
    if set(by_id) - expected_ids:
        raise ValueError(
            "Predictions include IDs outside the selected evaluation partition."
        )
    details = []
    for row in rows:
        env = runtime.ToolEnv("train", row["id"], root=root)
        # Training evaluation only, outside the agent; supported by kit README.
        expected = copy.deepcopy(env.get_state())
        expected.update(copy.deepcopy(row["label"]["final_state"]))
        pred = by_id.get(row["id"])
        if pred is None:
            details.append(
                {"id": row["id"], "score": 0.0, "state_match": False, "missing": True}
            )
            continue
        calls = pred["tool_calls"]
        rejected = 0
        for call in calls:
            result = env.call(call["name"], call.get("arguments", {}))
            rejected += result.get("ok") is False
        actual_hash = env.get_state_hash()
        hash_valid = actual_hash == pred["state_hash"]
        state_ok = hash_valid and actual_hash == runtime.state_hash(expected)
        score = (
            score_calls(calls, row["label"]["tool_calls"], catalog, state_ok)
            if hash_valid
            else 0.0
        )
        trace = (traces or {}).get(row["id"], {})
        timed_out = bool(trace.get("timed_out"))
        execution_error = bool(trace.get("execution_error"))
        matches = maximum_matches(calls, row["label"]["tool_calls"], catalog)
        details.append(
            {
                "id": row["id"],
                "score": score,
                "state_match": state_ok,
                "hash_valid": hash_valid,
                "schema_rejections": rejected,
                "timed_out": timed_out,
                "score_with_recorded_timeouts": 0.0
                if timed_out or execution_error
                else score,
                "execution_error": execution_error,
                "matched_calls": matches,
                "call_f1_ignoring_state": score_calls(
                    calls, row["label"]["tool_calls"], catalog, True
                ),
                "has_history": bool(row.get("history")),
                "stop_reason": trace.get("stop_reason"),
                "predicted_calls": len(calls),
                "gold_calls": len(row["label"]["tool_calls"]),
                "elapsed_seconds": trace.get("elapsed_seconds"),
            }
        )
    n = len(rows)
    return {
        "kind": "TRAIN PROXY — not official scorer or competition score",
        "limitations": [
            "whitespace tokenization for fuzzy text",
            "exact argument keys and JSON value types",
            "timings are from the development machine, excluding model load; no hard GPU watchdog",
        ],
        "samples": n,
        "missing_predictions": n - len(by_id),
        "score": 100 * sum(d["score"] for d in details) / n if n else 0,
        "score_with_recorded_timeouts": 100
        * sum(d.get("score_with_recorded_timeouts", 0) for d in details)
        / n
        if n
        else 0,
        "state_match_rate": sum(d["state_match"] for d in details) / n if n else 0,
        "timeouts": sum(d.get("timed_out", False) for d in details),
        "execution_errors": sum(d.get("execution_error", False) for d in details),
        "details": details,
    }

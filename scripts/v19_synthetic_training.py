"""CPU conversion primitives for verified synthetic trajectories, not a trainer.

Callers must supply an approved synthetic manifest. This module does not discover
datasets, generate tasks, export a corpus or authorize a training run.
"""

from __future__ import annotations

import copy
from collections import Counter

from build_trajectories import step_examples
from v15_coverage import reachable_pairs, trim_post_eos
from v19_synthetic import canonical, parse_reply, verify, visible_messages

from lifemate.native_agent import parse_native_plan


def verified_trajectory(task, outcome, catalog, env_factory):
    """Reuse the frozen semantic contract and replay actual calls before conversion.

    Generated state is verifier-only. Student messages use the native inference
    renderer, never the teacher system policy, reference actions or final hash.
    """
    visible_messages(task)
    if (
        task["id"] != outcome["id"]
        or task["app"] != outcome["app"]
        or task.get("purpose") == "heldout_never_train"
        or outcome.get("failure")
        or not verify(task, outcome, catalog)["accepted"]
    ):
        raise ValueError("Unverified synthetic trajectory")
    replies = [parse_reply(text) for text in outcome["generations"]]
    if not replies or replies[-1] is not None or any(x is None for x in replies[:-1]):
        raise ValueError("Missing or premature teacher terminal decision")
    calls = outcome["actual_calls"]
    if replies[:-1] != calls or [s["action"] for s in outcome["observations"]] != calls:
        raise ValueError("Teacher decisions differ from actual calls")
    installed = {
        name
        for app in task["visible_input"]["context"]["installed_apps"].values()
        for name in app["tools"]
    } | {"sys.ask_missing_info"}
    specs = {t["name"]: t for app in catalog["apps"] for t in app["tools"]}
    env = env_factory(task)
    steps = []
    for recorded in outcome["observations"]:
        action = recorded["action"]
        name, arguments = action["name"], action["arguments"]
        if name not in installed or name not in specs:
            raise ValueError("Synthetic call uses unavailable tool")
        if set(arguments) - specs[name]["parameters"].get("properties", {}).keys():
            raise ValueError("Synthetic call has unknown arguments")
        result = env.call(name, copy.deepcopy(arguments))
        if (
            not result.get("ok")
            or result.get("done") is False
            or canonical(result) != canonical(recorded["result"])
        ):
            raise ValueError("Synthetic observation does not match fresh execution")
        steps.append({"action": copy.deepcopy(action), "result": copy.deepcopy(result)})
    if env.get_tool_calls() != calls or env.get_state_hash() != outcome["state_hash"]:
        raise ValueError("Synthetic replay log or effect changed")
    trajectory = {
        "id": task["id"],
        "item": copy.deepcopy(task["visible_input"]),
        "steps": steps,
    }
    asks = [
        i
        for i, step in enumerate(steps)
        if step["action"]["name"] == "sys.ask_missing_info"
    ]
    if asks and asks != [len(steps) - 1]:
        raise ValueError("Synthetic actions follow a terminal ask")
    return trajectory


def render_complete(trajectory, catalog, tokenizer, eos_ids):
    """Return all reachable decisions atomically, preserving native prompt parity.

    Any oversized prompt/target fails the whole trajectory. No prefix-only source,
    target truncation, teacher prose target or post-clarification EOS is retained.
    """
    rows = reachable_pairs(
        trajectory, step_examples(trajectory, catalog, "native", tokenizer)
    )
    rendered = []
    for row in rows.values():
        row = trim_post_eos(row, tokenizer, eos_ids)
        if row["total_tokens"] > 16384 or row["prompt_tokens"] + 256 > 16384:
            raise ValueError(
                "Synthetic trajectory exceeds context limit; never truncate"
            )
        tokens = tokenizer.encode(row["completion"], add_special_tokens=False)
        parsed, _ = parse_native_plan(tokenizer.decode(tokens[:-1]), catalog)
        expected = (
            [] if row["terminal"] else [trajectory["steps"][row["step"]]["action"]]
        )
        if parsed != expected:
            raise ValueError("Student target differs from actual synthetic action")
        row["input_mode"] = "verified_synthetic"
        rendered.append(row)
    return rendered


def build_training_rows(
    tasks, outcomes, catalog, env_factory, tokenizer, eos_ids, *, forbidden_ids
):
    """Build complete sources in memory and report every rejected attempt.

    The caller supplies the approved task manifest and the complete run, including
    failures. This never generates replacement tasks, pools attempts, writes a
    corpus or grants approval. Existing competition IDs must be excluded before
    mixing synthetic sources into a separately registered training recipe.
    """
    task_ids = [task["id"] for task in tasks]
    outcome_ids = [outcome["id"] for outcome in outcomes]
    if (
        not task_ids
        or len(set(task_ids)) != len(task_ids)
        or len(set(outcome_ids)) != len(outcome_ids)
        or set(task_ids) != set(outcome_ids)
    ):
        raise ValueError("Require exactly one outcome per approved synthetic task")
    if set(task_ids) & set(forbidden_ids):
        raise ValueError("Synthetic source collides with a competition source")
    by_id = {outcome["id"]: outcome for outcome in outcomes}
    flat = {tool["name"]: tool for app in catalog["apps"] for tool in app["tools"]}
    rows, attempts = [], []
    attempted_apps, retained_apps = Counter(), Counter()
    for task in tasks:
        attempted_apps[task["app"]] += 1
        outcome = by_id[task["id"]]
        result = verify(task, outcome, catalog)
        reasons = result["reasons"]
        if result["accepted"]:
            try:
                trajectory = verified_trajectory(task, outcome, catalog, env_factory)
                complete = render_complete(trajectory, flat, tokenizer, eos_ids)
            except ValueError as error:
                reasons = [str(error)]
            else:
                rows.extend(complete)
                retained_apps[task["app"]] += 1
        attempts.append(
            {
                "id": task["id"],
                "app": task["app"],
                "retained": not reasons,
                "reasons": reasons,
            }
        )
    retained = sum(attempt["retained"] for attempt in attempts)
    return rows, {
        "attempted_sources": len(tasks),
        "retained_sources": retained,
        "rejected_sources": len(tasks) - retained,
        "decisions": len(rows),
        "attempted_by_app": dict(attempted_apps),
        "retained_by_app": dict(retained_apps),
        "attempts": attempts,
    }

"""Resolve a historical ambiguity from observed IDs and an explicit final choice."""

from __future__ import annotations

import copy
import random


def make_row(catalog, banks, app, sid, seed, templates):
    from c_synth_disambiguation import TARGETS, solve
    from c_synth_disambiguation import make_row as ambiguous
    from c_synth_scenarios import fixture
    from synthlib import replay

    row = ambiguous(catalog, banks, app, sid, seed, templates)
    collection, target, _, _ = TARGETS[app]
    observed = row["label"]["tool_results"][0]
    options = observed[collection]
    if len(options) != 2:
        raise ValueError("The historical clarification must offer two matches")
    # Recover the typed quantity from the identical deterministic fixture, never
    # from the spoken request. The historical ambiguity builder uses this value.
    _, _, typed = fixture(templates, app, sid, random.Random(seed))
    decision = random.Random(seed ^ 0xC19)
    selected = decision.choice(options)
    other = next(x for x in options if x["id"] != selected["id"])
    corrected = bool(seed % 2)
    words = random.Random(seed ^ 0xC1900)
    bank = banks[app]["resolved_choice"]
    history = [
        {"role": "user", "audio_text": row["audio_text"]},
        {
            "role": "assistant",
            "text": bank["question"],
            "tool_calls": row["label"]["tool_calls"],
            "tool_results": row["label"]["tool_results"],
        },
    ]
    if corrected:
        history += [
            {
                "role": "user",
                "audio_text": words.choice(bank["pending"]).format(name=other["name"]),
            },
            {"role": "assistant", "text": bank["waiting_reply"]},
        ]
    fields = {"name": selected["name"], "old": other["name"]}
    row["audio_text"] = words.choice(
        bank["corrections"] if corrected else bank["answers"]
    ).format(**fields)
    row["history"] = history
    row["label"] = {"tool_calls": [], "tool_results": []}
    row["meta"].update(
        family="history_correction",
        resolved_candidate_choice=True,
        corrected_pending_choice=corrected,
        requested_quantity=typed["q"],
        chosen_name=selected["name"],
        target_tool=target,
        read_uses=[],
        locked_spoken_slots=list(fields.values()) + bank["logic_words"],
    )
    row["meta"].pop("candidate_choice", None)
    env, before, _ = replay(row)
    candidates = [x for x in observed[collection] if x["name"] == fields["name"]]
    action = solve(app, {collection: candidates}, typed["q"])
    check = env.validate(action["name"], action["arguments"])
    if not check["ok"] or action["name"] != target:
        raise ValueError("Final explicit choice must resolve one observed ID")
    result = copy.deepcopy(env.call(action["name"], action["arguments"]))
    if not result.get("ok") or before == env.get_state():
        raise ValueError("Resolved selection must perform exactly one write")
    row["label"].update(tool_calls=[action], tool_results=[result])
    row["state_hash_final"] = env.get_state_hash()
    return row

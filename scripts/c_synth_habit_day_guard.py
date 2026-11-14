"""Log a named habit only when its observed last date precedes the requested day."""

from __future__ import annotations

import copy
import random
from datetime import date, timedelta

from v19_synthetic import call

CASES = ("already_logged", "consecutive", "gap", "first")


def make_row(catalog, banks, app, sid, seed, templates, *, family, case=None, known=None):
    from c_synth_scenarios import fixture
    from synthlib import make_env

    if app != "habit_tracker" or family not in ("lookup_act", "history_correction", "conditions"):
        raise ValueError("Habit day guards require a supported habit family")
    case = case or CASES[seed % len(CASES)]
    if case not in CASES:
        raise ValueError("Unknown habit date boundary")
    known = family == "history_correction" if known is None else known
    state, context, _ = fixture(templates, app, sid, random.Random(seed))
    rng = random.Random(seed ^ 0xC510)
    today = date.fromisoformat(context["current_time"][:10])
    day = today - timedelta(days=seed % 2)
    target, other = state[app]["habits"][:2]
    target["name"] += rng.choice((" buổi sáng", " buổi chiều", " buổi tối", " sau bữa trưa"))
    name = target["name"]
    previous = {
        "already_logged": day,
        "consecutive": day - timedelta(days=1),
        "gap": day - timedelta(days=rng.randint(2, 9)),
        "first": None,
    }[case]
    old_streak = 0 if previous is None else rng.randint(1, 14)
    target.update(last_logged=previous.isoformat() if previous else None, streak=old_streak)
    # The unrelated habit is already recorded; it must never be logged again.
    other.update(last_logged=day.isoformat(), streak=rng.randint(1, 14))
    state[app]["logs"] = [{"id": sid + "-other-log", "habit_id": other["id"], "date": day.isoformat()}]
    if previous:
        state[app]["logs"].append({"id": sid + "-prior-log", "habit_id": target["id"], "date": previous.isoformat()})
    rng.shuffle(state[app]["habits"])
    config = banks[app]["habit_day_guard"]
    if any(len(set(config.get(mode, []))) < 20 for mode in ("known", "unknown", "history")):
        raise ValueError("Habit guards require twenty authored forms per mode")
    words = random.Random(seed ^ 0xC511)
    spoken_day = words.choice([
        "hôm nay" if day == today else "hôm qua",
        f"ngày {day.day}/{day.month}/{day.year}",
        f"ngày {day.day} tháng {day.month} năm {day.year}",
    ])
    fields = {"name": name, "day": spoken_day}
    row = {
        "id": sid, "audio_text": words.choice(config["known" if known else "unknown"]).format(**fields),
        "context": context, "history": [], "environment": state,
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": family, "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "target_tool": "habit_tracker.log",
            "habit_day_guard": {"case": case, "known": known, "name": name, "day": day.isoformat()},
            "read_uses": [], "locked_spoken_slots": [name, spoken_day, *config["logic_words"]],
        },
    }
    env = make_env(row)
    before = copy.deepcopy(env.get_state())
    lookup = call("habit_tracker.list_habits")
    observed = copy.deepcopy(env.call(lookup["name"], lookup["arguments"]))
    if not observed.get("ok") or before != env.get_state():
        raise ValueError("Habit inventory must be a successful read")
    matches = [(i, h) for i, h in enumerate(observed["habits"]) if h["name"] == name]
    if len(matches) != 1:
        raise ValueError("The spoken name must uniquely resolve a habit")
    index, selected = matches[0]
    # last_logged is sufficient only when it is not after the requested day.
    # Do not infer an older unlogged date from a newer last_logged value.
    last = selected.get("last_logged")
    if last and last > day.isoformat():
        raise ValueError("A last-date read cannot establish an earlier day's log status")
    decision = last != day.isoformat()
    calls, results = ([], []) if known else ([lookup], [observed])
    if known:
        row["history"] = [
            {"role": "user", "audio_text": words.choice(config["history"]).format(**fields)},
            {"role": "assistant", "text": "Đây là danh sách và ngày ghi gần nhất vừa tra được.",
             "tool_calls": [lookup], "tool_results": [observed]},
        ]
    else:
        row["meta"]["read_uses"] = [{
            "call": 0, "purpose": "condition", "path": ["habits", index, "last_logged"],
            "op": "eq", "value": day.isoformat(), "decision": not decision,
            "explanation": "The observed latest date decides whether the requested day is already recorded.",
        }]
    if decision:
        action = call("habit_tracker.log", habit_id=selected["id"], date=day.isoformat())
        check = env.validate(action["name"], action["arguments"])
        result = copy.deepcopy(env.call(action["name"], action["arguments"]))
        if not check["ok"] or not result.get("ok") or result.get("done") is False:
            raise ValueError((check, result))
        calls.append(action)
        results.append(result)
    after = env.get_state()
    expected = copy.deepcopy(before)
    if decision:
        updated = next(h for h in expected[app]["habits"] if h["id"] == selected["id"])
        updated.update(last_logged=day.isoformat(), streak=old_streak + 1 if case == "consecutive" else 1)
        new_logs = [r for r in after[app]["logs"] if r not in before[app]["logs"]]
        if len(new_logs) != 1 or new_logs[0]["habit_id"] != selected["id"] or new_logs[0]["date"] != day.isoformat():
            raise ValueError("Exactly one log for the requested habit and day is required")
        expected[app]["logs"].extend(new_logs)
    if after != expected:
        raise ValueError("Habit guard changed an unrelated record or the wrong streak")
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    row["meta"].update(condition_decision=decision)
    row["meta"]["habit_day_guard"].update(logged_now=decision, observed_last_logged=last)
    return row

"""Typed old-app follow-ups for C's mixed new-app scenarios."""

from datetime import timedelta


def followup(state, context, bank, values, rng):
    """Select a typed goal first; wording only renders its locked slots."""
    from synthlib import SPECS

    tool = rng.choice(sorted(bank["mixed_actions"]))
    app = tool.split(".")[0]
    day_offset = rng.randint(1, 6)
    day = values["today"] + timedelta(days=day_offset)
    hour = rng.randint(9, 17)
    start = f"{day.isoformat()}T{hour:02d}:00:00+07:00"
    end = f"{day.isoformat()}T{hour + 2:02d}:00:00+07:00"
    date_words = rng.choice(bank["mixed_dates"]).format(
        offset=day_offset, day=day.day, month=day.month, year=day.year
    )
    text_fields = {
        "when": f"{hour} giờ {date_words}",
        "until": f"{hour + 2} giờ {date_words}",
    }
    title = rng.choice(bank["mixed_values"]["titles"])
    if tool == "shopping_list.add":
        item = rng.choice(bank["mixed_values"]["items"])
        args = {"name": item, "quantity": values["q"]}
        text_fields.update(item=item, q=str(values["q"]))
        state[app] = {"items": []}
    elif tool == "reminders.create":
        args = {"content": title, "time": start, "repeat": "once"}
        text_fields["title"] = title
        state[app] = {"reminders": []}
    elif tool == "calendar.create_event":
        location = rng.choice(bank["mixed_values"]["locations"])
        args = {"title": title, "start": start, "end": end, "location": location}
        text_fields.update(title=title, location=location)
        state[app] = {"events": []}
    elif tool == "tasks.add":
        args = {"title": title, "due": start, "priority": "high"}
        text_fields["title"] = title
        state[app] = {"tasks": []}
    else:
        raise ValueError("Unsupported typed follow-up")
    context["installed_apps"][app] = {
        "tools": [name for name in SPECS if name.startswith(app + ".")]
    }
    state["_meta"]["tools"] = list(
        dict.fromkeys(state["_meta"]["tools"] + context["installed_apps"][app]["tools"])
    )
    phrase = rng.choice(bank["mixed_actions"][tool]).format(**text_fields)
    locked = list(text_fields.values()) + bank["mixed_logic_words"][tool]
    return {"name": tool, "arguments": args}, phrase, locked

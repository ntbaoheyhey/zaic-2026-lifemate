"""Render typed dates and clocks from C-authored banks without parsing wording."""

import random
from datetime import timedelta


def spoken_number(value, words):
    """Canonical Vietnamese clock numerals from an authored token inventory."""
    if not 0 <= value < 60:
        raise ValueError("Clock numeral outside 0..59")
    if value <= 10:
        return words["digits"][value]
    tens, ones = divmod(value, 10)
    prefix = (
        words["digits"][10]
        if tens == 1
        else words["digits"][tens] + " " + words["tens"]
    )
    suffix = (
        words["five_tail"]
        if ones == 5
        else words["one_tail"]
        if ones == 1 and tens > 1
        else words["digits"][ones]
    )
    return prefix + (" " + suffix if ones else "")


def clock_fields(hour, minute, words):
    def period(h):
        return words["periods"][0 if h < 12 else 1 if h == 12 else 2 if h < 18 else 3]

    h12 = hour if hour <= 12 else hour - 12
    next_hour = hour + 1
    next_h12 = next_hour if next_hour <= 12 else next_hour - 12
    return {
        "hour": hour,
        "hour_words": spoken_number(hour, words),
        "h12": h12,
        "h12_words": spoken_number(h12, words),
        "period": period(hour),
        "minute": minute,
        "minute02": f"{minute:02d}",
        "minute_words": spoken_number(minute, words),
        "next_hour": next_hour,
        "next_words": spoken_number(next_hour, words),
        "next_h12": next_h12,
        "next_h12_words": spoken_number(next_h12, words),
        "next_period": period(next_hour),
    }


def configure(values, bank, seed):
    """Choose the typed minute first; all phrase selection leaves that goal fixed."""
    forms = bank["spoken_time"]
    rng = random.Random(seed ^ 0xC14)
    result = dict(values)
    minute = rng.choice((15, 30, 45))
    result["minute"] = minute
    clock_kind = "half" if minute == 30 else "quarter_to" if minute == 45 else "exact"
    if rng.random() < 0.4:
        clock_kind = "exact"
    result["spoken_clock"] = rng.choice(forms["clock"][clock_kind]).format(
        **clock_fields(values["hour"], minute, forms["words"])
    )
    today, day = values["today"], values["day"]
    monday = today - timedelta(days=today.weekday())
    week_delta = (day - monday).days // 7
    delta = (day - today).days
    date_forms = [
        ("calendar", phrase.format(day=day.day, month=day.month, year=day.year))
        for phrase in forms["calendar"]
    ]
    if str(delta) in forms["relative"]:
        date_forms.append(("relative", forms["relative"][str(delta)]))
    if str(week_delta) in forms["weeks"]:
        date_forms.append(
            (
                "weekday",
                forms["weekdays"][day.weekday()]
                + " "
                + forms["weeks"][str(week_delta)],
            )
        )
    date_kind, result["spoken_day"] = rng.choice(date_forms)
    result["temporal_variant"] = {
        "clock": clock_kind,
        "date": date_kind,
        "minute": minute,
    }
    return result

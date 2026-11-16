"""Clarification from visible, indistinguishable running appliances."""

import re
import unicodedata


def norm(text):
    return " ".join(unicodedata.normalize("NFC", str(text)).casefold().split())


def mentioned(value, text):
    return bool(value) and bool(
        re.search(r"(?<!\w)" + re.escape(norm(value)) + r"(?!\w)", text)
    )


TYPES = {
    "washer": ("máy giặt", "máy đang giặt"),
    "dryer": ("máy sấy", "máy đang sấy"),
    "dishwasher": ("máy rửa bát", "máy rửa chén"),
    "air_purifier": ("máy lọc không khí",),
}


def clarify_appliance(action, item, observations):
    if action.get("name") != "appliances.stop":
        return action, None
    args = action.get("arguments", {})
    if not isinstance(args, dict):
        return action, None
    selected = args.get("appliance_id")
    request = item.get("request", "")
    if (
        not isinstance(selected, str)
        or not isinstance(request, str)
        or any(c in request for c in '"“”«»')
    ):
        return action, None
    request = norm(request)
    if not re.search(r"\b(?:tắt|dừng|ngưng)\b", request):
        return action, None
    if (
        re.search(
            r"\b(?:tắt|dừng|ngưng) (?:hết|tất cả|cả|hai|ba|bốn|[2-9]|bất kỳ|bất cứ|toàn bộ)\b",
            request,
        )
        or re.search(r"\b(?:đừng|chưa|không|khỏi) (?:tắt|dừng|ngưng)\b", request)
        or re.search(r"\b(?:nào cũng|tùy)\b", request)
    ):
        return action, None
    history = item.get("history", [])
    allobs = []
    single_starts = []
    for turn in history:
        if turn.get("role") != "assistant":
            continue
        calls = turn.get("tool_calls", [])
        results = turn.get("tool_results", [])
        if len(calls) != len(results):
            return action, None
        starts = [
            c.get("arguments", {}).get("appliance_id")
            for c in calls
            if c.get("name") == "appliances.start_cycle"
        ]
        if len(starts) == 1:
            single_starts.extend(starts)
        allobs.extend(zip(calls, results))
    allobs.extend(observations)
    records = {}
    for call, result in allobs:
        name = call.get("name")
        if name not in ("appliances.list", "appliances.start_cycle", "appliances.stop"):
            continue
        if not isinstance(result, dict) or result.get("ok") is not True:
            return action, None
        if name == "appliances.list":
            values = result.get("appliances")
            if not isinstance(values, list):
                return action, None
            records = {}
            for value in values:
                if (
                    not isinstance(value, dict)
                    or not isinstance(value.get("id"), str)
                    or value["id"] in records
                    or not all(
                        isinstance(value.get(k), str) for k in ("name", "room", "type")
                    )
                ):
                    return action, None
                records[value["id"]] = value
        else:
            value = result.get("item")
            if (
                not isinstance(value, dict)
                or value.get("id") != call.get("arguments", {}).get("appliance_id")
                or not all(
                    isinstance(value.get(k), str) for k in ("name", "room", "type")
                )
            ):
                return action, None
            if value["id"] in records:
                records[value["id"]] = value
    if selected not in records or selected in single_starts:
        return action, None
    active = [
        r
        for r in records.values()
        if isinstance(r.get("state"), dict) and r["state"].get("status") == "running"
    ]
    if selected not in {r["id"] for r in active}:
        return action, None
    types = [
        k for k, labels in TYPES.items() if any(mentioned(v, request) for v in labels)
    ]
    if len(types) == 1:
        group = [r for r in active if r.get("type") == types[0]]
    elif not types and re.search(
        r"\b(?:tắt|dừng|ngưng) (?:bớt )?một (?:cái|máy)\b", request
    ):
        group = active
    else:
        return action, None
    if len(group) < 2 or selected not in {r["id"] for r in group}:
        return action, None
    # Any current distinguishing token conservatively leaves model choice intact.
    token_sets = [
        set(re.findall(r"\w+", norm(r.get("name", "") + " " + r.get("room", ""))))
        for r in group
    ]
    common = set.intersection(*token_sets)
    for r, tokens in zip(group, token_sets):
        if mentioned(r["id"], request) or any(
            mentioned(w, request) for w in tokens - common
        ):
            return action, None
    # A unique historical location/name mention may bind an anaphoric object.
    for turn in history:
        if turn.get("role") != "user":
            continue
        text = norm(turn.get("text", ""))
        hits = [
            any(mentioned(w, text) for w in tokens - common) or mentioned(r["id"], text)
            for r, tokens in zip(group, token_sets)
        ]
        if sum(hits) == 1:
            return action, None
    return {
        "name": "sys.ask_missing_info",
        "arguments": {"tool_name": "appliances.stop", "params": ["appliance_id"]},
    }, {
        "reason": "multiple_indistinguishable_running_appliances",
        "candidates": len(group),
        "source": "visible_tool_observations",
    }

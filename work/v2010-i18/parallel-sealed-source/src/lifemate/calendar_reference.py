"""Bounded calendar facts derived only from the visible request and clock."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_DAY_NAMES = (
    "thứ hai",
    "thứ ba",
    "thứ tư",
    "thứ năm",
    "thứ sáu",
    "thứ bảy",
    "chủ nhật",
)
_WEEKDAYS = re.compile(
    r"(?<!\w)(?:thứ\s+(hai|ba|tư|bốn|năm|sáu|bảy|[2-7])|chủ\s+nhật)(?!\w)"
)
_DAY_INDEX = {"hai": 0, "ba": 1, "tư": 2, "bốn": 2, "năm": 3, "sáu": 4, "bảy": 5}
_DAY_INDEX.update({str(i + 2): i for i in range(6)})


def calendar_reference(item):
    """Offer weekday/date arithmetic without resolving the requested action.

    The model still selects the relevant week, clock time and event. No tool
    call is inserted or rewritten; missing/naive clocks abstain. Only weekday
    names mentioned in the current request receive a bounded three-week table.
    """
    request, context = item.get("request"), item.get("context")
    if not isinstance(request, str) or not isinstance(context, dict):
        return ""
    text = unicodedata.normalize("NFC", request).casefold()
    days = sorted(
        {_DAY_INDEX[m.group(1)] if m.group(1) else 6 for m in _WEEKDAYS.finditer(text)}
    )
    if not days:
        return ""
    clock, timezone = context.get("current_time"), context.get("timezone")
    if not isinstance(clock, str) or not isinstance(timezone, str):
        return ""
    try:
        now = datetime.fromisoformat(clock.replace("Z", "+00:00"))
        if now.tzinfo is None:
            return ""
        today = now.astimezone(ZoneInfo(timezone)).date()
        monday = today - timedelta(days=today.weekday())
        dates = {
            _DAY_NAMES[day]: {
                week: (monday + timedelta(days=day + offset)).isoformat()
                for week, offset in (
                    ("tuần trước", -7),
                    ("tuần này", 0),
                    ("tuần sau", 7),
                )
            }
            for day in days
        }
    except (ValueError, OverflowError, ZoneInfoNotFoundError):
        return ""
    facts = {
        "hôm nay": today.isoformat(),
        "thứ hôm nay": _DAY_NAMES[today.weekday()],
        **dates,
    }
    return (
        "\nLỊCH THAM CHIẾU từ context.current_time, tuần bắt đầu thứ hai. "
        "Đây chỉ là bảng ngày/thứ; chọn tuần theo yêu cầu, giữ giờ và mốc sự kiện "
        "theo dữ liệu đã thấy, không tự thêm hành động:\n"
        + json.dumps(facts, ensure_ascii=False, separators=(",", ":"))
    )

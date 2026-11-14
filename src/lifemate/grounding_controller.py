"""Default-off, schema-checked read recovery using only executed tool results."""

from __future__ import annotations

import copy
import json
import re
import unicodedata
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .calendar_reference import _DAY_NAMES

FORMAT_VERSION = "v26-grounding-1"
UNTRANSLATED_NOTE = (
    "Từ điển không có mục tương ứng; nếu người dùng yêu cầu lưu hoặc gửi bản dịch, "
    "hãy tự dịch câu định nói rồi dùng bản dịch đó."
)


def fold(text):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
        if unicodedata.category(c) != "Mn"
    )


# Generic language fillers only, independent of any sample or entity inventory.
_STOP = frozenset(
    fold("""
tìm kiếm công thức cách nấu làm món mua cho tôi mình em anh chị của và với loại
cái chiếc các những một giúp xem đơn hàng sản phẩm vé chuyến sự kiện buổi đêm
chương trình xin hãy vui lòng muốn cần đặt tìm kiếm
""").split()
)
_TEXT_FIELDS = (
    "query",
    "name",
    "near",
    "destination",
    "origin",
    "location",
    "room",
    "pickup",
    "dropoff",
    "stop",
    "route",
    "channel",
)
_TRAVEL = frozenset({"train_bus_tickets.search", "flights.search"})


def shorten_search_text(text):
    """Keep the two longest non-filler tokens, stably, in their original order.

    Folding determines filler membership and length; spelling is preserved for
    tool matching. The same function is used by training and inference.
    """
    tokens = re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text), re.UNICODE)
    eligible = [
        (i, token) for i, token in enumerate(tokens) if fold(token) not in _STOP
    ]
    selected = sorted(eligible, key=lambda pair: (-len(fold(pair[1])), pair[0]))[:2]
    return " ".join(token for _, token in sorted(selected))


def list_lengths(value):
    """Lengths of returned list fields, including nested result envelopes."""
    if not isinstance(value, dict):
        return []
    out = []
    for child in value.values():
        if isinstance(child, list):
            out.append(len(child))
        elif isinstance(child, dict):
            out.extend(list_lengths(child))
    return out


def empty_read_result(result):
    if not isinstance(result, dict):
        return False
    lengths = list_lengths(result)
    if result.get("ok") is True and lengths and not any(lengths):
        return True
    message = result.get("message", "")
    return (
        result.get("done") is False
        and isinstance(message, str)
        and any(term in fold(message) for term in ("khong tim thay", "not found"))
    )


def recovery_candidates(action, result, catalog, allowed):
    """Plan at most two reads; the caller validates and executes them in order.

    A later candidate is admissible only if the preceding real result is still
    empty. Required-argument restrictions are never bypassed (including date).
    """
    name, arguments = action.get("name"), action.get("arguments")
    tool = catalog.get(name, {})
    if (
        name not in allowed
        or tool.get("kind") != "read"
        or not isinstance(arguments, dict)
        or not empty_read_result(result)
        or name in {"chat_ott.read_chat", "email.read"}
    ):
        return []
    if name == "stocks.get_quote":
        names = ["stocks.get_portfolio"] + sorted(
            n for n in allowed if n.startswith("stocks.list")
        )
        for target in names:
            spec = catalog.get(target, {})
            if (
                target in allowed
                and spec.get("kind") == "read"
                and not spec.get("parameters", {}).get("required")
            ):
                return [
                    {"stage": "portfolio", "action": {"name": target, "arguments": {}}}
                ]
        return []
    if name in _TRAVEL:
        relaxed = {k: v for k, v in arguments.items() if k not in {"date", "type"}}
        return (
            [
                {
                    "stage": "drop_travel_filters",
                    "action": {"name": name, "arguments": relaxed},
                }
            ]
            if relaxed != arguments
            else []
        )
    properties = tool.get("parameters", {}).get("properties", {})
    if any(k == "id" or k.endswith("_id") for k in arguments):
        return []
    fields = [
        k
        for k in _TEXT_FIELDS
        if k in properties
        and properties[k].get("type") == "string"
        and not any(
            p in properties[k] for p in ("enum", "const", "x-ref", "format", "pattern")
        )
        and isinstance(arguments.get(k), str)
        and arguments[k].strip()
    ]
    if not fields:
        return []
    # Relax every free-text filter together; retain numeric and enum constraints.
    required = tool.get("parameters", {}).get("required", [])
    shortened, broadened = copy.deepcopy(arguments), copy.deepcopy(arguments)
    for key in fields:
        shortened[key] = shorten_search_text(arguments[key])
        # The kit rejects empty required strings. Keep one generic token instead;
        # optional free-text fields retain the original empty-query fallback.
        broadened[key] = (
            max(shortened[key].split(), key=lambda token: len(fold(token)), default="")
            if key in required
            else ""
        )
    fallback_stage = (
        "required_text_token"
        if any(key in required for key in fields)
        else "empty_query"
    )
    out, seen = [], [arguments]
    for stage, args in (("shorten", shortened), (fallback_stage, broadened)):
        empty_required = any(
            isinstance(args.get(key), str) and not args[key].strip() for key in required
        )
        if args not in seen and not empty_required:
            out.append({"stage": stage, "action": {"name": name, "arguments": args}})
            seen.append(args)
    return out


def recovery_messages(action, result, call_id):
    """Native chat-template input, identical to an ordinary model-emitted call."""
    return [
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"id": call_id, "type": "function", "function": copy.deepcopy(action)}
            ],
        },
        {
            "role": "tool",
            "name": action["name"],
            "tool_call_id": call_id,
            "content": json.dumps(result, ensure_ascii=False, separators=(",", ":")),
        },
    ]


def render_date_table(item):
    """Bounded dates from the visible clock; no request-dependent date guessing."""
    context = item.get("context", {})
    if not isinstance(context, dict):
        return ""
    clock, timezone = context.get("current_time"), context.get("timezone")
    if not isinstance(clock, str) or not isinstance(timezone, str):
        return ""
    try:
        current = datetime.fromisoformat(clock.replace("Z", "+00:00"))
        if current.tzinfo is None:
            return ""
        today = current.astimezone(ZoneInfo(timezone)).date()
        monday = today - timedelta(days=today.weekday())

        def day(offset):
            value = today + timedelta(days=offset)
            return f"{_DAY_NAMES[value.weekday()]} {value.isoformat()}"

        facts = {
            "hôm nay": day(0),
            "ngày mai": day(1),
            "ngày kia": day(2),
            "cuối tuần này": [(monday + timedelta(days=i)).isoformat() for i in (5, 6)],
            "tuần này": {
                _DAY_NAMES[i]: (monday + timedelta(days=i)).isoformat()
                for i in range(7)
            },
            "tuần sau": {
                _DAY_NAMES[i]: (monday + timedelta(days=i + 7)).isoformat()
                for i in range(7)
            },
            "14 ngày tới": [day(i) for i in range(1, 15)],
        }
    except (ValueError, OverflowError, ZoneInfoNotFoundError):
        return ""
    return (
        "\nBẢNG NGÀY từ context.current_time và timezone; tuần bắt đầu thứ hai:\n"
        + json.dumps(facts, ensure_ascii=False, separators=(",", ":"))
    )


def _source_language(text, explicit):
    if isinstance(explicit, str) and re.fullmatch(
        r"[a-z]{2}(?:-[a-z]+)?", explicit.lower()
    ):
        return explicit.lower().split("-")[0]
    if re.search(
        r"[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉĩịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", text.casefold()
    ):
        return "vi"
    for language, pattern in (
        ("ja", r"[\u3040-\u30ff]"),
        ("ko", r"[\uac00-\ud7af]"),
        ("zh", r"[\u4e00-\u9fff]"),
        ("ru", r"[\u0400-\u04ff]"),
    ):
        if re.search(pattern, text):
            return language
    words = set(re.findall(r"[a-z]+", fold(text)))
    if (
        len(
            words
            & {
                "the",
                "is",
                "are",
                "this",
                "that",
                "please",
                "your",
                "you",
                "we",
                "will",
                "would",
                "my",
            }
        )
        >= 2
    ):
        return "en"
    return None


def untranslated_note(action, result):
    if (
        action.get("name") != "translator.translate"
        or not isinstance(result, dict)
        or result.get("ok") is not True
    ):
        return ""
    args = action.get("arguments", {})
    text, target = args.get("text"), args.get("to_lang")
    if (
        not isinstance(text, str)
        or not text.strip()
        or not isinstance(target, str)
        or result.get("translation") != text
    ):
        return ""
    source = _source_language(text, args.get("from_lang") or result.get("from_lang"))
    return (
        UNTRANSLATED_NOTE if source and target.lower().split("-")[0] != source else ""
    )

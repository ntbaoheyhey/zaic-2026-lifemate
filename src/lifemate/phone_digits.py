"""Ground phone recipients in an unambiguous digit string in the current request."""

from __future__ import annotations

import re
import unicodedata

_DIGITS = dict(
    zip(
        ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"],
        "0123456789",
    )
)
_TOKEN = r"(?:" + "|".join(_DIGITS) + r"|[0-9]+)"
_RUN = re.compile(r"(?<!\w)" + _TOKEN + r"(?:[\s,]+" + _TOKEN + r")*(?!\w)")
_ACTIONS = re.compile(r"(?<!\w)(gọi|nhắn)(?!\w)")


def repair_phone_digits(action, item):
    """Copy a directly addressed number before an actual phone/SMS execution.

    Require one current-request phone action and one complete domestic digit
    sequence. Abstain on multiple numbers, quoted message content, cardinal
    numbers, ambiguous arguments and absent targets. Never infer a digit,
    consult history/demos/labels, or create an unproposed tool call.
    """
    name, args = action.get("name"), action.get("arguments", {})
    if name not in {"phone.call", "sms.send"} or not isinstance(args, dict):
        return action, None
    original, contact = args.get("phone_number"), args.get("contact_id")
    if not isinstance(original or contact, str) or (original and contact):
        return action, None
    request = item.get("request")
    if not isinstance(request, str):
        return action, None
    text = unicodedata.normalize("NFC", request).casefold()
    actions = list(_ACTIONS.finditer(text))
    cue = "gọi" if name == "phone.call" else "nhắn"
    if len(actions) != 1 or actions[0].group() != cue:
        return action, None
    candidates = []
    for match in _RUN.finditer(text):
        tokens = re.findall(r"\w+", match.group())
        digits = "".join(_DIGITS.get(t, t) for t in tokens)
        if len(digits) >= 9:
            candidates.append((match, digits))
    if len(candidates) != 1:
        return action, None
    match, digits = candidates[0]
    if not 9 <= len(digits) <= 15 or not digits.startswith("0"):
        return action, None
    start = actions[0].start()
    if start >= match.start():
        return action, None
    context = text[start : match.start()]
    if len(context) > 100 or re.search(
        r"\b(?:là|rằng|nội dung|bảo|hỏi|nhắc|đừng|khỏi)\b|[\n]", context
    ):
        return action, None
    if any(c in text[: match.end()] for c in '"“”«»'):
        return action, None
    if re.search(r"\b(?:đừng|không|khỏi|chưa)\s+(?:cần\s+)?$", text[:start]):
        return action, None
    if re.match(
        r"\s*(?:mươi|mười|trăm|nghìn|ngàn|triệu|tỷ|phần)(?!\w)", text[match.end() :]
    ):
        return action, None
    if digits == original:
        return action, None
    repaired = {k: v for k, v in args.items() if k != "contact_id"}
    repaired["phone_number"] = digits
    return {"name": name, "arguments": repaired}, {
        "from": original or contact,
        "to": digits,
        "source": "current_request",
    }

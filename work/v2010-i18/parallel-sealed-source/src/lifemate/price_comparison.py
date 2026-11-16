"""Optional arithmetic facts from one explicit gold-price condition and a read."""

import re
import unicodedata
from decimal import Decimal, InvalidOperation

from .argument_repair import DIGITS, integer_words


def threshold_value(text):
    """Parse explicit VND amounts; refuse unclear or mixed numeric notation."""
    match = re.fullmatch(r"([0-9]{1,9}(?:,[0-9]{1,3})?) (triệu|nghìn|ngàn|tỷ)", text)
    if match:
        scale = {"triệu": 10**6, "nghìn": 1000, "ngàn": 1000, "tỷ": 10**9}
        return Decimal(match[1].replace(",", ".")) * scale[match[2]]
    if re.fullmatch(r"[0-9]{1,12} đồng", text):
        return Decimal(text.split()[0])
    words = text.split()
    if not words or words[-1] not in {"triệu", "nghìn", "ngàn", "tỷ"}:
        return None
    # Common spoken omission: "trăm hai mốt" = "một trăm hai mươi mốt".
    if words[0] == "trăm":
        words.insert(0, "một")
    if (
        len(words) >= 3
        and DIGITS.get(words[-3], 0) >= 2
        and words[-2] in {"mốt", "lăm"}
    ):
        words.insert(-2, "mươi")
    value = integer_words(words)
    return Decimal(value) if value is not None else None


def price_comparison(item, call, result):
    """Describe arithmetic only. Never choose, rewrite, execute or suppress actions."""
    request = item.get("request")
    if not isinstance(request, str) or len(request) > 2000:
        return None
    if any(c in request for c in '"“”«»'):
        return None
    text = " ".join(unicodedata.normalize("NFC", request.casefold()).split())
    if re.search(r"\b(?:nhầm|à không|không phải|đừng|thôi khỏi)\b", text):
        return None
    if text.count(" thì ") < 1:
        return None
    condition = text.split(" thì ", 1)[0]
    if re.search(r"\b(?:không|chưa|hoặc|hay|và)\b", condition):
        return None
    types = set(re.findall(r"\b(?:sjc|nhẫn)\b", condition))
    if len(types) != 1 or "vàng" not in condition:
        return None
    kind = "sjc" if "sjc" in types else "ring"
    fields = re.findall(r"\b(?:bán ra|mua vào|mua vô)\b", condition)
    if len(fields) != 1:
        return None
    field = "sell" if fields[0] == "bán ra" else "buy"
    comparisons = list(re.finditer(r"\b(trên|dưới|lớn hơn|ít hơn)\s+(.+)$", condition))
    if len(comparisons) != 1:
        return None
    comparator = comparisons[0]
    if comparator.start() < condition.index(fields[0]):
        return None
    threshold = threshold_value(comparator[2])
    if threshold is None or threshold <= 0:
        return None
    if call.get("name") != "gold_price.get_price":
        return None
    if call.get("arguments", {}).get("type") != kind:
        return None
    if not isinstance(result, dict) or result.get("ok") is not True:
        return None
    prices = result.get("prices")
    if not isinstance(prices, list):
        return None
    candidates = [p for p in prices if isinstance(p, dict) and p.get("type") == kind]
    if len(candidates) != 1 or candidates[0].get("unit") != "VND/lượng":
        return None
    raw = candidates[0].get(field)
    if type(raw) not in (int, float):
        return None
    try:
        observed = Decimal(str(raw))
    except InvalidOperation:
        return None
    if not observed.is_finite() or observed < 0:
        return None
    op = ">" if comparator[1] in {"trên", "lớn hơn"} else "<"
    satisfied = observed > threshold if op == ">" else observed < threshold
    fact = {
        "source": "gold_price.get_price",
        "type": kind,
        "field": field,
        "observed": format(observed, "f"),
        "operator": op,
        "threshold": format(threshold, "f"),
        "unit": "VND/lượng",
        "satisfied": satisfied,
    }
    fact["content"] = (
        "PHÉP SO SÁNH từ yêu cầu hiện tại và kết quả tool vừa thực thi: "
        f"{kind}.{field}: {fact['observed']} {op} {fact['threshold']} VND/lượng = "
        + ("ĐÚNG. " if satisfied else "SAI. ")
        + "Đây chỉ là kết quả tính toán, không phải yêu cầu mới. "
        "Chỉ thực hiện nhánh được người dùng cho phép theo điều kiện này; "
        "giữ các việc độc lập và không tự thêm hành động."
    )
    return fact

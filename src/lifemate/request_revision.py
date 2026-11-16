"""Optional current-request self-correction guidance; no transcript rewriting."""

import re
import unicodedata

REQUEST_REVISION = (
    "\nSỬA LỜI TRONG YÊU CẦU: Đọc hết câu trước khi gọi tool. "
    "Khi người dùng tự sửa hoặc rút lại một ý (à không, à nhầm, thôi khỏi, "
    "thôi đừng), chỉ làm ý sau cùng còn hiệu lực cho phần đó. "
    "Không làm bước đã bị rút lại, không làm cả lựa chọn cũ lẫn mới. "
    "Các yêu cầu độc lập còn lại vẫn cần hoàn tất; không dừng toàn bộ chỉ vì "
    "một phần bị hủy. Nếu phần sửa chưa xác định được đối tượng thì hỏi lại, "
    "không đoán từ phần đã bỏ.\n"
)


def request_revision(item):
    """Only a fixed prompt may be added, from an explicit repair in this turn."""
    request = item.get("request", "")
    if not isinstance(request, str) or any(c in request for c in '"“”«»'):
        return ""
    text = " ".join(unicodedata.normalize("NFC", request.casefold()).split())
    match = re.search(r"\b(?:[àờ] (?:không|nhầm)|ấy quên|thôi (?:khỏi|đừng))\b", text)
    if not match or not re.search(r"\w", text[: match.start()]):
        return ""
    if not re.search(r"\w", text[match.end() :]):
        return ""
    return REQUEST_REVISION

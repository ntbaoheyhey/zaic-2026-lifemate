"""Optional prompt support for explicit current-request conditions."""

import re
import unicodedata

CONDITIONAL_BRANCH = (
    "\nNHÁNH ĐIỀU KIỆN: Với yêu cầu nếu/thì, trước bước phụ thuộc hãy "
    "đối chiếu điều kiện với dữ liệu đã quan sát đúng trường và đơn vị. "
    "Nếu chưa có dữ liệu phù hợp thì đọc bằng tool; không đọc lại khi đã có. "
    "Điều kiện đúng chỉ làm nhánh đúng, sai chỉ làm nhánh ngược nếu được yêu cầu. "
    "Hoàn tất mọi hành động trong nhánh được chọn; không trộn hành động của "
    "hai nhánh và không kết thúc ngay sau khi chỉ đọc điều kiện. "
    "Giữ các phần độc lập ngoài điều kiện; không bịa dữ liệu để chọn nhánh.\n"
)


def conditional_branch(item):
    """Add a fixed instruction only; never infer a branch or manufacture calls."""
    request = item.get("request", "")
    if not isinstance(request, str) or any(c in request for c in '"“”«»'):
        return ""
    text = " ".join(unicodedata.normalize("NFC", request.casefold()).split())
    if not re.search(r"\bthì\b", text):
        return ""
    if not re.search(
        r"\b(?:nếu|đủ|không đủ|chưa đủ|trên|dưới|quá|mưa|trúng)\b"
        r"[^.;!?]{0,200}\bthì\b",
        text,
    ):
        return ""
    return CONDITIONAL_BRANCH

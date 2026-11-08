"""Optional guidance for explicit appliance scheduling dependencies."""

import re
import unicodedata

APPLIANCE_DELAY = (
    "\nHẸN GIỜ THIẾT BỊ: Khi yêu cầu hẹn chạy, delay_minutes phải phản ánh "
    "giờ người dùng muốn, không bỏ trường này để máy chạy ngay. "
    "Nếu giờ gắn với báo thức, lịch hẹn hay tin nhắn, dùng thông tin đã có "
    "trong lịch sử/kết quả tool; nếu chưa có thì đọc bằng tool phù hợp trước. "
    "Lấy giờ đích trừ CURRENT CONTEXT.current_time cùng múi giờ, đổi ra số "
    "phút nguyên không âm. Giữ đúng thiết bị và chu trình được yêu cầu. "
    "Không tự bịa giờ hoặc tự chuyển sang ngày mai; chưa xác định được thì "
    "hỏi lại. Giờ đã rõ thì không cần đọc lại.\n"
)


def appliance_delay(item):
    """Return fixed guidance, never infer a target time or insert tool calls."""
    request = item.get("request", "")
    if not isinstance(request, str) or any(c in request for c in '"“”«»'):
        return ""
    apps = item.get("context", {}).get("installed_apps", {})
    if not any(
        "appliances.start_cycle" in app.get("tools", []) for app in apps.values()
    ):
        return ""
    text = " ".join(unicodedata.normalize("NFC", request.casefold()).split())
    if not re.search(r"\b(?:chạy|giặt|rửa|nấu|sấy)\b", text):
        return ""
    if not re.search(r"\b(?:hẹn|đợi|chờ|đúng giờ|tới giờ|đến giờ)\b", text):
        return ""
    return APPLIANCE_DELAY

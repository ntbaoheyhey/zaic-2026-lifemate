"""Opt-in distinction between schema validity and requested argument coverage."""

OPTIONAL_RULE = "Không tự thêm optional argument không cần thiết."
REQUESTED_OPTIONAL_RULE = (
    "Không tự thêm optional argument không cần thiết. Optional trong schema "
    "chỉ có nghĩa là tool cho phép bỏ qua, không có nghĩa là được bỏ chi tiết "
    "người dùng đã yêu cầu. Nếu yêu cầu cuối nêu hoặc tham chiếu một chi tiết "
    "có argument tương ứng, truyền đúng giá trị đã xác định từ yêu cầu, context, "
    "history hoặc kết quả tool. Nếu chưa xác định được, tra cứu phù hợp hoặc "
    "hỏi thông tin thiếu; không tự chọn mặc định trái yêu cầu, không lấy giá trị "
    "ví dụ và không thêm chi tiết người dùng không yêu cầu."
)


def requested_optional(system):
    """Clarify one existing omission rule, preserving every other instruction."""
    if system.count(OPTIONAL_RULE) != 1:
        raise ValueError("Expected exactly one optional-argument instruction")
    return system.replace(OPTIONAL_RULE, REQUESTED_OPTIONAL_RULE)

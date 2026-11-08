"""Optional clause-level capability instruction; no inferred tool calls."""

CAPABILITY_RULE = "Nếu không có app xử lý yêu cầu thì kết thúc không gọi tool."
PARTIAL_CAPABILITY_RULE = (
    "Xét riêng từng phần độc lập của yêu cầu cuối: phần không có tool phù hợp "
    "thì bỏ qua, không dùng tool khác để thay thế. Vẫn hoàn tất các phần còn lại "
    "bằng tool được cung cấp; không làm phần phụ thuộc kết quả chưa có. "
    "Chỉ kết thúc không gọi tool khi không còn phần nào thực hiện được."
)


def partial_capability(system):
    """Replace exactly the old capability sentence without changing other rules."""
    if system.count(CAPABILITY_RULE) != 1:
        raise ValueError("Expected exactly one capability instruction")
    return system.replace(CAPABILITY_RULE, PARTIAL_CAPABILITY_RULE)

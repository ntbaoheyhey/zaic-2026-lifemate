"""Opt-in distinction between observed identifiers and resolved referents."""

REFERENCE_RULE = "Không bịa ID: lấy từ context/history hoặc tool đọc cần thiết."
GROUNDED_REFERENT_RULE = (
    "Không bịa ID: lấy từ context/history hoặc tool đọc cần thiết. "
    "Một giá trị đã xuất hiện chưa chứng minh đó là đối tượng người dùng muốn. "
    "Đối chiếu mô tả, quan hệ và điều kiện của yêu cầu cuối với các mục đã thấy. "
    "Nếu chưa xác định duy nhất, dùng tool đọc có thể phân biệt; nếu vẫn thiếu "
    "thông tin thì hỏi bằng sys.ask_missing_info cho đúng tool đích và argument. "
    "Không tự chọn mục đầu tiên, gần nhất hay vừa nhắc chỉ vì thứ tự. "
    "Khi đã xác định đủ đối tượng thì thực hiện, không hỏi hay đọc lặp."
)


def referent_grounding(system):
    """Expand one provenance sentence; do not inspect or rewrite sample data."""
    if system.count(REFERENCE_RULE) != 1:
        raise ValueError("Expected exactly one reference instruction")
    return system.replace(REFERENCE_RULE, GROUNDED_REFERENT_RULE)

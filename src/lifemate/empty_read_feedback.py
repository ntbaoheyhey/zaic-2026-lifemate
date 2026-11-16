"""Optional single reminder after an actual filtered read returns empty lists."""


def empty_read_feedback(call, result, catalog):
    name = call.get("name")
    if catalog.get(name, {}).get("kind") != "read":
        return None
    arguments = call.get("arguments")
    if not isinstance(arguments, dict) or not any(
        value is not None and value != "" for value in arguments.values()
    ):
        return None
    if (
        not isinstance(result, dict)
        or result.get("ok") is not True
        or result.get("done") is False
    ):
        return None
    lists = {key: value for key, value in result.items() if isinstance(value, list)}
    if not lists or any(lists.values()):
        return None
    return {
        "tool": name,
        "empty_fields": sorted(lists),
        "content": (
            f"Kết quả vừa thực thi của {name} có các danh sách "
            + ", ".join(sorted(lists))
            + " rỗng. Điều này chưa chứng minh bộ lọc/tên/ngày vừa dùng là đúng. "
            "Đối chiếu các tham số với yêu cầu hiện tại, lịch sử nhìn thấy và "
            "kết quả tool đã có; chỉ sửa hoặc đọc bằng tool khác khi các nguồn "
            "đó cung cấp căn cứ rõ. Không tự đoán tên/ID/ngày, không nới bộ lọc "
            "trái yêu cầu và không lặp lại cùng lời gọi. Nếu vẫn thiếu căn cứ "
            "thì hỏi thông tin thiếu hoặc dừng; không coi yêu cầu đã hoàn tất. "
            "Đây là nhắc kiểm tra kết quả, không phải yêu cầu hành động mới."
        ),
    }

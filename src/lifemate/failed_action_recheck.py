"""One bounded review of an observed write that explicitly did not complete."""


def failed_action_feedback(trace, catalog, allowed):
    """Inspect actual results only; never retry a completed tool family or ask."""
    pending = set()
    for event in trace:
        call, result = event.get("executed"), event.get("result")
        if not isinstance(call, dict) or not isinstance(result, dict):
            continue
        name = call.get("name")
        if name == "sys.ask_missing_info":
            pending.clear()
            continue
        if name not in allowed or catalog.get(name, {}).get("kind") != "write":
            continue
        if result.get("ok") is False or result.get("done") is False:
            pending.add(name)
        elif result.get("ok") is True:
            # A successful later call may already implement the fallback.
            # Clearing the whole family is intentionally conservative.
            pending.discard(name)
    if not pending:
        return None
    names = sorted(pending)
    return {
        "candidate_tools": names,
        "content": (
            "Rà lại đúng một lần trước khi kết thúc: kết quả tool đã thực thi báo "
            "ok=false hoặc done=false, nên thao tác đó chưa hoàn thành. Các tool "
            f"chưa có lần thành công sau đó: {', '.join(names)}. "
            "Đối chiếu yêu cầu cuối và lỗi thực tế đã thấy. Chỉ sửa nếu yêu cầu còn "
            "hiệu lực và có đủ bằng chứng; nếu thiếu thông tin thì dùng "
            "sys.ask_missing_info. Không đoán ID, tên hay giá trị, không lặp lại "
            "nguyên lời gọi thất bại, không làm lại thao tác đã thành công. "
            "Không tự đổi người nhận, đối tượng hoặc mở rộng quyền ngoài yêu cầu. "
            "Nếu không có cách sửa được phép thì dừng. Đây là rà soát, không bắt "
            "buộc gọi tool."
        ),
    }

"""Visible-request cues for one bounded check of an unfinished action.

This detector proposes no tool calls. The model must still evaluate conditions,
resolve references, and choose to act, ask, or stop using its existing context.
"""

import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFD", text.casefold()).replace("đ", "d")
    return " ".join(
        re.sub(
            r"[^a-z0-9 ]", " ", "".join(c for c in text if not unicodedata.combining(c))
        ).split()
    )


# Action cues are language rules, not entities, IDs, or panel-specific values.
ACTION_CUES = (
    (r"nhac", ("reminders.create",)),
    (r"bao thuc", ("alarm.create",)),
    (r"goi lai|goi cho|goi co|goi anh|goi chi", ("phone.call",)),
    (r"nhan|gui tin", ("sms.send", "chat_ott.send_message")),
    (r"tra loi", ("email.reply",)),
    (r"thanh toan|tra.*hoa don|hoa don.*tra", ("bill_payment.pay",)),
    (r"tu dong tra|tu dong thanh toan", ("bill_payment.schedule_autopay",)),
    (r"luu|ghi chu", ("notes.create", "maps.save_place")),
    (r"them.*viec|tao.*viec", ("tasks.add",)),
    (r"gach.*viec|danh dau.*xong", ("tasks.complete",)),
    (r"dat.*ve|dat.*chuyen bay", ("flights.book",)),
    (r"giu.*sach|giu.*cuon|dat.*sach", ("library.reserve",)),
    (r"theo doi.*kenh|kenh.*theo doi", ("podcast_radio.subscribe",)),
    (r"mo.*nghe|phat.*bai", ("music.play", "podcast_radio.play")),
    (r"ghi.*phut|ghi.*khoa|ghi.*hoc", ("learning.log_progress",)),
    (r"gui.*vi tri", ("chat_ott.send_location",)),
    (
        r"huy (?:giup|gium|luon|cai|chuyen|goi|lich|cuoc|don|ve)",
        ("subscriptions.cancel", "ride_hailing.cancel", "calendar.cancel_event"),
    ),
    (r"ghi hinh", ("tv.record",)),
    (r"cai.*canh bao|dat.*canh bao", ("home_energy.set_alert",)),
    (r"tao.*lich|tao.*su kien", ("calendar.create_event",)),
)


def completion_feedback(item, calls, catalog, allowed):
    """Return feedback only for action cues before any actual mutation/ask.

    Unknown tool kinds fail closed. History is deliberately not scanned: old
    instructions are not new authority. Negated/retracted requests are skipped.
    """
    if any(catalog.get(c["name"], {}).get("kind") != "read" for c in calls):
        return None
    raw_request = " ".join(
        unicodedata.normalize("NFC", item["request"]).casefold().split()
    )
    # Keep accents for negation: "dùng" (use) is not "đừng" (do not), and
    # "khoản" (payment/item) is not "khoan" (wait).
    if re.search(r"\b(?:đừng|khoan|không cần|chưa cần|bỏ đi|thôi khỏi)\b", raw_request):
        return None
    request = normalize(raw_request)
    if re.search(r"\b(?:da|co)\b.*\b(?:chua|khong)\s*$", request):
        return None
    candidates = sorted(
        {
            name
            for cue, names in ACTION_CUES
            if re.search(r"\b(?:" + cue + r")\b", request)
            for name in names
            if name in allowed and catalog.get(name, {}).get("kind") == "write"
        }
    )
    if not candidates:
        return None
    names = ", ".join(candidates)
    return {
        "candidate_tools": candidates,
        "content": (
            "Rà lại yêu cầu cuối đúng một lần: lượt này mới tra cứu hoặc chưa gọi tool, "
            "chưa thực hiện thao tác thay đổi nào. Yêu cầu có từ chỉ hành động liên quan "
            f"đến các tool đang có: {names}. "
            "Đối chiếu yêu cầu cuối, history và kết quả tool đã thấy: nếu hành động còn "
            "thiếu và điều kiện đã thoả thì thực hiện; nếu thiếu tham số bắt buộc thì "
            "hỏi bằng sys.ask_missing_info. Không đoán ID hay giá trị. Không làm lại "
            "việc trong history, không đọc lặp dữ liệu đã có. Nếu điều kiện không thoả, "
            "người dùng đã rút yêu cầu, chỉ hỏi thông tin hoặc không còn việc thì dừng. "
            "Danh sách trên chỉ là gợi ý rà soát, không phải yêu cầu gọi mọi tool."
        ),
    }

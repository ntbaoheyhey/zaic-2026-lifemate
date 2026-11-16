"""C-authored date/clock renderings; no corpus examples are read."""
import json
from pathlib import Path

forms = {
    "words": {
        "digits": ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười"],
        "tens": "mươi", "five_tail": "lăm", "one_tail": "mốt",
        "periods": ["sáng", "trưa", "chiều", "tối"],
    },
    "clock": {
        "exact": [
            "{hour} giờ {minute} phút",
            "{hour_words} giờ {minute_words} phút",
            "{hour}:{minute02}",
            "{h12} giờ {minute} phút {period}",
            "{h12_words} giờ {minute_words} phút {period}",
            "{hour} giờ {minute_words} phút",
            "{hour_words} giờ {minute} phút",
            "{h12}h{minute02} {period}",
        ],
        "half": [
            "{hour} giờ rưỡi",
            "{hour_words} giờ rưỡi",
            "{h12} giờ rưỡi {period}",
            "{h12_words} giờ rưỡi {period}",
            "đúng {hour} giờ ba mươi phút",
            "{hour_words} giờ ba mươi",
        ],
        "quarter_to": [
            "{next_hour} giờ kém mười lăm",
            "{next_words} giờ kém mười lăm",
            "{next_h12} giờ kém mười lăm {next_period}",
            "{next_h12_words} giờ kém mười lăm {next_period}",
            "đúng {hour} giờ bốn mươi lăm phút",
            "{hour_words} giờ bốn mươi lăm",
        ],
    },
    "calendar": [
        "{day}/{month}/{year}",
        "ngày {day} tháng {month} năm {year}",
        "ngày {day}/{month}/{year}",
    ],
    "weekdays": ["thứ hai", "thứ ba", "thứ tư", "thứ năm", "thứ sáu", "thứ bảy", "chủ nhật"],
    "weeks": {"-1": "tuần trước", "0": "tuần này", "1": "tuần tới"},
    "relative": {
        "-1": "hôm qua", "0": "hôm nay", "1": "ngày mai", "2": "ngày mốt",
        "3": "ba ngày nữa", "4": "bốn ngày nữa", "5": "năm ngày nữa",
        "6": "sáu ngày nữa", "7": "bảy ngày nữa",
    },
}
for app in ("grocery", "parking", "train_bus_tickets", "habit_tracker"):
    path = Path("work/c-synth/banks") / (app + ".yaml")
    bank = json.loads(path.read_text())
    assert "spoken_time" not in bank, app
    bank["spoken_time"] = forms
    path.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n")
print("Four app banks extended with twenty clock forms and weekday/relative dates")

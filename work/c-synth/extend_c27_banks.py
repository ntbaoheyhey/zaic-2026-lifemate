"""Original spoken ranking instructions; no corpus or analysis input."""

import json
from pathlib import Path

source = Path("work/c-synth/c26-banks")
target = Path("work/c-synth/c27-banks")
target.mkdir(exist_ok=False)

frames = [
    "Ờ, {scope}. {exclude}. {rank}; {act}. Không có lựa chọn đủ điều kiện thì thôi nha.",
    "Mình muốn {scope}. {exclude}. {rank}. {act}, nhưng thiếu chỗ thì đừng đặt nhé.",
    "À, nhờ bạn xét {scope}; {exclude}. {rank} rồi {act}. Hổng có cái phù hợp thì dừng nghen.",
    "Giúp mình với {scope}. {rank}; nhớ {exclude}. {act} khi có lựa chọn đạt yêu cầu thôi.",
    "Nha, mình cần {scope}. {exclude}; {rank}. {act}, không đạt thì giữ nguyên.",
    "Cứ lấy {scope} làm phạm vi giùm. {exclude}. {rank}, sau đó {act}; không có thì thôi.",
    "Ờm, xét {scope} nhé. {exclude} trước; {rank}. Có cái phù hợp mới {act}.",
    "Dạ, nhờ chọn trong {scope}. {rank}, đồng thời {exclude}. {act} nếu còn lựa chọn hợp lệ.",
    "Mình tính chọn từ {scope}. {exclude}. {rank}; rồi {act}. Không đủ chỗ thì bỏ qua nha.",
    "Bạn xử lý giùm {scope}: {exclude}, {rank}. {act} với lựa chọn đạt yêu cầu; không có thì dừng.",
    "À nhớ giúp mình, phạm vi là {scope}. {exclude}. {rank}; {act}. Hổng đạt thì thôi nghen.",
    "Với {scope}, {exclude}. {rank}. Khi tìm được lựa chọn phù hợp thì {act}, không được thì thôi.",
    "Mình cần trong {scope} thôi nha. {rank}; {exclude}. {act} sau khi chọn được, thiếu chỗ thì dừng.",
    "Ờ, theo thứ tự này giúp: xét {scope}, {exclude}, {rank}, rồi {act}. Không có thì giữ nguyên.",
    "Nhờ bạn chọn hộ từ {scope}. {exclude} nha; {rank}. Có lựa chọn hợp lệ thì {act}, còn không thì thôi.",
    "Dùm mình việc này: {scope}; {exclude}; {rank}. {act} chỉ khi đạt đủ yêu cầu nhé.",
    "Nghen, chỉ xét {scope}. {exclude}, sau đó {rank}. Được thì {act}; hổng được thì để nguyên.",
    "Mình chốt điều kiện cho {scope}: {exclude}. {rank}; {act} nếu còn phương án phù hợp.",
    "À, trong {scope} thì {exclude}. {rank} nha. Chọn xong hãy {act}, không có thì khỏi đặt.",
    "Làm giúp mình từ {scope} nhé: {rank}; {exclude}. {act} với phương án hợp lệ, nếu không có thì thôi.",
]
specs = {
    "parking": {
        "scope": "các bãi đỗ quanh {place}",
        "exclude": "bỏ {excluded} ra",
        "rank": "trong các bãi còn chỗ, chọn giá mỗi giờ thấp nhất; nếu bằng giá thì chọn bãi còn nhiều chỗ trống nhất",
        "act": "đặt một chỗ từ {when}, đỗ {q} giờ",
        "history_request": "Tra giúp các bãi đỗ gần {place} với giá mỗi giờ và số chỗ đang trống nha.",
    },
    "train_bus_tickets": {
        "scope": "các chuyến {vehicle} từ {origin} đến {destination} vào {day}",
        "exclude": "loại hãng {excluded}",
        "rank": "chỉ xét chuyến còn đủ {q} ghế, lấy giá vé thấp nhất; ngang giá thì lấy chuyến khởi hành sớm nhất",
        "act": "đặt {q} ghế trên chuyến đã chọn",
        "history_request": "Xem danh sách {vehicle} đi từ {origin} đến {destination} vào {day}, gồm giá vé, giờ đi và ghế còn lại giùm mình.",
    },
    "event_tickets": {
        "scope": "các chương trình tìm được với từ khóa {query}",
        "exclude": "loại chương trình {excluded}",
        "rank": "trong các chương trình còn đủ {q} vé, chọn giá một vé rẻ nhất; nếu ngang giá thì chọn chương trình còn nhiều vé nhất",
        "act": "đặt {q} vé cho chương trình đó",
        "history_request": "Tìm các chương trình theo từ khóa {query}, cho mình xem giá một vé và số vé còn nhé.",
    },
}
for path in source.glob("*.yaml"):
    bank = json.loads(path.read_text())
    if path.stem in specs:
        spec = specs[path.stem]
        forms = [text.format(**spec) for text in frames]
        bank["tied_choice"] = {
            "unknown": ["Tra và cho mình xem danh sách trước nhé. " + text for text in forms],
            "known": ["Dùng kết quả bạn vừa tra ở trên nhé. " + text for text in forms],
            "history_request": spec["history_request"],
            "logic_words": ["giá", "mỗi giờ", "một vé", "thấp nhất", "rẻ nhất", "bằng giá", "ngang giá", "sớm nhất", "nhiều", "còn", "đủ", "loại", "bỏ", "ra", "trước", "dừng", "khỏi", "đừng", "chỉ"],
        }
        bank["c27_provenance"] = "C-authored secondary ranking wording; only runtime field semantics and U2 invented fixtures."
    (target / path.name).write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n")
print("Three ranking banks; twenty known and twenty unknown forms each.")

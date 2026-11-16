"""C-authored wording only; no corpus or analysis inputs."""
import json
from pathlib import Path

pending = [
    "Mình tính thế này: {request}. Khoan làm, để mình kiểm lại ngày.",
    "Tạm ghi ý định này nha: {request}. Chưa thực hiện vội.",
    "Dự định của mình là: {request}. Nhưng chờ mình xác nhận ngày đã.",
    "Ờ, mình đang cân nhắc: {request}. Đừng thao tác ngay nhé.",
    "Cho mình nói trước: {request}. Khoan bấm gì, lịch còn phải xem lại.",
    "Mình định nhờ: {request}. Đợi chút, để kiểm tra ngày cho chắc.",
    "Nghe mình nói đã nha: {request}. Chưa cần làm lúc này.",
    "Đây mới là dự tính: {request}. Chờ mình chốt lại ngày.",
    "Trước mắt mình muốn: {request}. Nhưng đừng thực hiện, mình còn xem lịch.",
    "À, ý định ban đầu là: {request}. Để mình nghĩ lại ngày rồi mới làm.",
    "Mình nháp yêu cầu như vầy: {request}. Khoan tiến hành nghen.",
    "Tạm thời mình tính: {request}. Chưa làm nhé, đợi mình nói lại ngày.",
    "Để mình nói dự kiến: {request}. Mình chưa chốt ngày nên đừng làm vội.",
    "Yêu cầu mình đang soạn là: {request}. Chờ mình kiểm tra thêm một chút.",
    "Mình đang nghĩ tới việc này: {request}. Chưa thao tác gì nha.",
    "Ghi nhận dự định giúp: {request}. Đợi mình xác nhận rồi mới thực hiện.",
    "Mình nói trước thôi: {request}. Ngày còn chưa chắc, khoan làm nhé.",
    "Kế hoạch tạm là: {request}. Hổng cần làm ngay, mình xem lại lịch đã.",
    "Mình định làm thế này: {request}. Chờ một lát, đừng thực hiện trước.",
    "Ờ, nghe dự tính của mình: {request}. Để mình chốt ngày rồi hãy làm.",
]
answers = [
    "À, sửa ngày từ {old_day} sang {new_day} nhé; các phần khác giữ nguyên, giờ làm giúp mình.",
    "Mình nói nhầm ngày, lấy {new_day} thay cho {old_day}, còn lại như cũ. Thực hiện nha.",
    "Chốt {new_day} nghen, hổng phải {old_day}. Những phần còn lại không đổi, làm luôn giúp mình.",
    "Đổi riêng ngày thành {new_day}, bỏ ngày {old_day} vừa nói. Giờ mình đồng ý làm rồi.",
    "Ờ, ngày đúng là {new_day}, không phải {old_day}; mấy chi tiết kia giữ y, làm dùm mình.",
    "Mình kiểm lại rồi, phải là {new_day} thay vì {old_day}. Cứ theo các phần còn lại mà thực hiện nhé.",
    "Lấy ngày {new_day}, đừng lấy {old_day} nha. Ngoài ngày ra giữ nguyên, giờ tiến hành được rồi.",
    "Cho mình sửa đúng một chỗ: {old_day} đổi thành {new_day}. Phần khác như cũ, thực hiện giúp.",
    "Chốt lại nha, {new_day} mới đúng, {old_day} là mình nhớ nhầm. Mấy phần khác vẫn vậy, làm đi nhé.",
    "Mình đổi ý về ngày thôi: chuyển từ {old_day} sang {new_day}. Giữ các thông tin khác và làm giúp mình.",
    "À quên, dùng {new_day} thay {old_day}; không đổi gì khác đâu. Giờ làm luôn nghen.",
    "Ngày vừa nói chưa đúng, sửa thành {new_day} chứ không phải {old_day}. Các phần khác như trước, thực hiện nha.",
    "Đừng dùng ngày {old_day}, mình chốt {new_day}. Giữ nguyên những gì còn lại rồi làm giúp.",
    "Mình xác nhận ngày mới là {new_day}, thay cho {old_day}. Ngoài chuyện đó không sửa gì, làm luôn nhé.",
    "Sửa lại ngày nhé: từ {old_day} thành {new_day}. Giờ thực hiện với các thông tin khác như cũ.",
    "Hồi nãy mình nói {old_day}, giờ chốt {new_day}. Chỉ thay ngày thôi rồi làm giúp mình nha.",
    "Mình xem lịch xong rồi, lấy {new_day}, không lấy {old_day}. Những phần khác giữ nguyên, tiến hành đi.",
    "Ngày cần dùng là {new_day}, còn {old_day} bỏ qua nhé. Cứ giữ các chi tiết khác và thực hiện giùm.",
    "À, phải đổi {old_day} sang {new_day}. Không cần sửa gì khác, mình chốt làm rồi nha.",
    "Chốt ngày {new_day} thay ngày {old_day} nghe. Mấy phần kia giữ vậy, giờ làm được rồi.",
]
for app in ("grocery", "parking", "train_bus_tickets", "habit_tracker"):
    path = Path("work/c-synth/banks") / (app + ".yaml")
    bank = json.loads(path.read_text())
    assert "date_corrections" not in bank
    bank["date_corrections"] = {
        "pending": pending, "answers": answers,
        "lookup_reply": "Đây là thông tin vừa tìm được.",
        "wait_reply": "Mình chờ bạn chốt ngày, chưa thực hiện yêu cầu đó.",
        "logic_words": ["đổi", "sửa", "thay", "nhầm", "giữ", "nguyên", "không", "chỉ", "đúng", "chốt", "đừng", "hổng"],
    }
    path.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n")
print("Four app banks now include 20 pending and 20 date-correction forms")

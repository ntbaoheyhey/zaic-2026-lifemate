"""Author additional non-action requests without reading any corpus."""
import json
from pathlib import Path

PHRASES = [
    "Cảm ơn nha, hiện tại mình không có thêm yêu cầu về {topic}.",
    "Mình hiểu rồi, phần {topic} chưa cần bạn làm gì tiếp đâu.",
    "Ừ mình xem được rồi, giờ không nhờ gì bên {topic} nữa.",
    "Thông tin về {topic} vậy là được, mình chưa cần thao tác thêm.",
    "Để mình suy nghĩ thêm đã, chuyện {topic} chưa có quyết định mới.",
    "Bạn nghe mình nói thôi nhé, về {topic} hiện không có yêu cầu nào.",
    "Mình nói hơi sớm, phần {topic} cứ để yên, đừng thực hiện gì hết.",
    "Đúng rồi, nhưng mình chỉ xác nhận đã hiểu thôi, chưa nhờ xử lý {topic}.",
    "Bên {topic} mình sẽ tự xem sau; bây giờ không yêu cầu trợ lý làm gì.",
    "Mình chưa cần thông tin hay thay đổi nào về {topic} lúc này.",
    "À thôi, mục {topic} hiện tại mình không muốn tra cứu hoặc cập nhật.",
    "Mình vẫn chưa xác định sẽ nhờ gì với {topic}, tạm thời không thao tác.",
    "Nhắc tới {topic} cho bạn biết vậy thôi, giờ không có việc phải làm.",
    "Tới đây được rồi nha, mình không cần thêm hành động nào về {topic}.",
    "Cứ giữ y vậy giúp mình; phần {topic} hiện không cần can thiệp.",
    "Khoan nhận việc mới về {topic} nha, mình chưa yêu cầu gì cả.",
    "Mình mới nghĩ tới {topic} chứ chưa nhờ bạn thực hiện việc cụ thể.",
    "Phần {topic} mình nói chơi thôi, không phải lệnh làm gì đâu.",
    "Ờ, chưa cần xem hoặc sửa {topic}; mình đang cân nhắc trong đầu thôi.",
    "Cảm ơn đã hỗ trợ, giờ mục {topic} mình để đó đã.",
    "Mình nghe rõ rồi nha, chuyện {topic} không có yêu cầu bổ sung.",
    "Rứa là mình hiểu rồi, tạm thời đừng làm thêm chi về {topic}.",
    "Chưa chốt được ý nào về {topic} hết, nên giờ đừng thao tác nghen.",
    "Mình chưa nhờ truy cập mục {topic}; chỉ đang nhắc tới chủ đề ấy.",
    "Cảm ơn, mình tự cân nhắc phần {topic} tiếp, bạn chưa cần giúp gì.",
    "Nghe vậy là được rồi, với {topic} mình không định làm bước nào nữa.",
    "Ý mình chỉ là nói về {topic}, chưa phải yêu cầu tra hay sửa thông tin.",
    "Tạm gác phần {topic} này lại giúp mình bằng cách không làm gì thêm.",
    "Mình để quyết định về {topic} sang lúc khác, hiện tại giữ nguyên nhé.",
    "Chưa cần phản hồi bằng thao tác gì đâu, mục {topic} mình còn nghĩ thêm.",
    "Bạn chưa phải làm gì cả, mình chỉ muốn nói đã nghe xong về {topic}.",
    "Giờ mình nghỉ chút, không có việc mới nào cần bạn làm với {topic}.",
    "Mình chưa sẵn sàng nhờ xử lý {topic}, vậy nên cứ để nguyên nha.",
    "Ờ, phần {topic} hôm nay tới đây thôi, chưa yêu cầu thêm bước nào.",
    "Mình xin dừng ý định làm việc với {topic}, không cần thao tác tiếp.",
    "Vừa rồi chỉ là mình cân nhắc {topic}, hiện chưa đưa yêu cầu cụ thể.",
    "Mình còn đang phân vân về {topic}, không cần hỏi hay thực hiện gì lúc này.",
    "Nói tới {topic} vậy thôi chứ mình hổng có nhờ làm gì mới hết.",
    "Cứ để mục {topic} như hiện tại nha, mình chưa cần xem lại hay thay đổi.",
    "Cảm ơn bạn nhé, mình khép chuyện {topic} ở đây và không yêu cầu thêm.",
]
for path in sorted(Path("work/c-synth/banks").glob("*.yaml")):
    bank = json.loads(path.read_text())
    bank["families"]["empty"] = list(dict.fromkeys(bank["families"]["empty"] + PHRASES))
    for group in bank["tool_families"].values():
        group["empty"] = list(dict.fromkeys(group["empty"] + PHRASES))
    bank["c05_empty_provenance"] = "40 C-authored acknowledgements and deferrals; each explicitly requests no action; no corpus input."
    path.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n")
print("Added 40 independently authored no-action utterances per app")

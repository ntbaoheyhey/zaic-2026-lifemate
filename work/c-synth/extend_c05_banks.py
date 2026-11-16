"""C-authored spoken additions from tool meanings; no corpus input."""
import json
from pathlib import Path

TOOLS = {
    "grocery.search": [
        "Để mình coi bên đi chợ có loại {item} nào.",
        "Bạn tra mặt hàng {item} ở cửa hàng thực phẩm hộ mình.",
        "Ờ, kiếm thông tin {item} trong mục đi chợ với.",
        "Món {item} bên cửa hàng thực phẩm ấy, mở kết quả tìm cho mình nghen.",
    ],
    "grocery.add_to_cart": [
        "Mình cần {item}, cho {q} hộp vào giỏ đi chợ thôi nhé.",
        "Giỏ thực phẩm của mình thiếu {item}, bỏ thêm {q} hộp vào giùm.",
        "Lấy {q} hộp {item} bỏ giỏ đi chợ cho mình, chưa thanh toán nha.",
        "Với món {item} thì mình lấy {q} hộp, thêm vô giỏ thực phẩm nghen.",
    ],
    "grocery.checkout": [
        "Giỏ đi chợ vậy là xong, đặt giao tới {address}{delivery}.",
        "Mình mua hết đồ trong giỏ thực phẩm đang có, gửi về {address}{delivery} nhé.",
        "Chốt đơn thực phẩm này cho mình, chỗ nhận là {address}{delivery}.",
        "Ờ, cho thanh toán giỏ đi chợ rồi giao {address}{delivery} giùm.",
    ],
    "recipes.search": [
        "Mình đang tính nấu {item}{serving_clause}, tra công thức giúp với.",
        "Món {item}{serving_clause} cần nguyên liệu gì, kiếm công thức giùm mình.",
        "Ờ, thử tìm cách chuẩn bị món {item}{serving_clause} nha.",
        "Cho mình kết quả tìm công thức {item}{serving_clause} nghen.",
    ],
    "recipes.get": [
        "Món {item} làm từng bước ra sao, mở đầy đủ hướng dẫn giùm.",
        "Mình muốn đọc kỹ công thức {item}, lấy cả phần các bước nấu nhé.",
        "Cho coi chi tiết từ nguyên liệu tới cách làm món {item} nha.",
        "Ờ, mở trang hướng dẫn đầy đủ cho {item} với.",
    ],
    "recipes.save": [
        "Công thức {item} này mình muốn giữ, thêm vào mục đã lưu nhé.",
        "Món {item} để dành nấu sau, lưu công thức giùm mình.",
        "Đưa cách làm {item} vào danh sách công thức của mình nghen.",
        "Mình chốt lưu công thức món {item}, bạn cất lại giúp.",
    ],
    "parking.find": [
        "Ở quanh {place} có chỗ gửi xe nào, tìm hộ mình.",
        "Bạn xem bãi đậu xe gần khu {place} giùm nhé.",
        "Mình cần biết các bãi xe chỗ {place}, tra thông tin với.",
        "Ờ, mở kết quả tìm bãi đỗ quanh {place} nghen.",
    ],
    "parking.list_sessions": [
        "Mình muốn kiểm tra lại toàn bộ lượt gửi xe đang ghi nhận.",
        "Ứng dụng đang có những phiên đỗ xe nào của mình vậy?",
        "Cho mình danh sách các lần đậu xe trên ứng dụng nhé.",
        "Ờ, coi lại các lượt gửi xe của tôi một chút.",
    ],
    "parking.reserve": [
        "Bãi {place} ấy, mình đặt một chỗ từ {when}, thời gian {q} giờ nhé.",
        "Đăng ký cho mình đỗ ở {place} trong {q} giờ, bắt đầu {when}.",
        "Tính từ {when}, giữ một chỗ bãi {place} cho {q} giờ giùm.",
        "Mình gửi xe ở bãi {place}, đặt trước từ {when} với thời lượng {q} giờ.",
    ],
    "parking.end_session": [
        "Lượt gửi xe đã đặt ở {place} xong rồi, kết thúc giúp mình.",
        "Mình chốt dừng phiên đậu xe đang đặt tại {place} nha.",
        "Cho kết thúc lượt giữ chỗ xe tại bãi {place} của mình.",
        "Ờ, phiên gửi xe ở {place} đang đặt ấy, đóng lại giùm.",
    ],
    "public_transit.find_routes": [
        "Từ {origin} qua {destination} có tuyến xe công cộng nào vậy?",
        "Mình xuất phát ở {origin}, muốn tới {destination}, tra tuyến xe buýt nhé.",
        "Bạn tìm đường đi bằng phương tiện công cộng từ {origin} đến {destination} hộ mình.",
        "Có tuyến xe buýt nối {origin} tới {destination} hông, xem giúp với.",
    ],
    "public_transit.next_departures": [
        "Ở trạm {origin}, những chuyến sắp khởi hành là chuyến nào?",
        "Mình cần lịch xe buýt sắp chạy khỏi {origin} nha.",
        "Bạn tra lượt khởi hành gần nhất tại trạm {origin} hộ mình.",
        "Ờ, coi giúp các chuyến tiếp theo ở {origin} nghen.",
    ],
    "public_transit.topup_card": [
        "Cho thẻ đi xe của mình tăng thêm {amount} đồng nhé.",
        "Mình nạp thêm vào thẻ giao thông một khoản {amount} đồng.",
        "Nạp hộ thẻ xe buýt, lần này là {amount} đồng nha.",
        "Ờ, chuyển {amount} đồng vào số dư thẻ đi lại giùm.",
    ],
    "pantry.list_items": [
        "Mình cần biết tủ bếp còn món nào với số lượng bao nhiêu.",
        "Bạn mở bảng tồn nguyên liệu trong tủ bếp hộ mình.",
        "Coi lại đồ dự trữ trong tủ giúp mình với.",
        "Ờ, liệt kê mọi món tủ bếp đang ghi nhận nghen.",
    ],
    "pantry.consume": [
        "Vừa dùng {q} gói {item} rồi, trừ khỏi tồn tủ bếp giùm mình.",
        "Phần {item} trong tủ mình đã lấy dùng {q} gói, ghi lại nha.",
        "Mình báo đã tiêu thụ {q} gói {item}, cập nhật lượng còn lại nhé.",
        "Trừ tồn kho tủ bếp giúp mình: {item}, đã dùng {q} gói.",
    ],
    "train_bus_tickets.search": [
        "Mình đi {destination} từ {origin} vào {day}, tìm {vehicle} giúp với.",
        "Bạn xem lịch {vehicle} tuyến {origin} đến {destination} cho {day} nha.",
        "Có {vehicle} khởi hành {day} từ {origin} sang {destination} hông?",
        "Ờ, tra lựa chọn {vehicle} đi từ {origin} tới {destination} vào {day} giùm.",
    ],
    "train_bus_tickets.book": [
        "Mình đặt {vehicle} đi {destination} từ {origin} vào {day}, lấy {q} chỗ nhé.",
        "Cho mua {q} vé {vehicle} vào {day}, xuất phát {origin}, tới {destination}.",
        "Tuyến {origin} tới {destination} vào {day}, đặt {q} ghế {vehicle} giùm mình.",
        "Ờ, giữ cho mình {q} chỗ chuyến {vehicle} từ {origin} sang {destination} đi {day}.",
    ],
    "train_bus_tickets.my_bookings": [
        "Mình muốn kiểm tra tất cả đặt chỗ tàu xe trong tài khoản.",
        "Những vé tàu xe đã đặt của mình còn ghi nhận ra sao?",
        "Bạn lấy danh sách lượt đặt tàu và xe cho mình coi với.",
        "Ờ, mở lại toàn bộ vé tàu xe của mình nha.",
    ],
    "train_bus_tickets.cancel": [
        "Tôi có đúng một vé tàu xe đang xác nhận, giờ cho hủy vé đó.",
        "Đặt chỗ tàu xe đã xác nhận duy nhất ấy, mình muốn bỏ nhé.",
        "Cho mình hủy lượt đặt tàu xe duy nhất còn ở trạng thái xác nhận.",
        "Ờ, vé tàu xe xác nhận chỉ một cái thôi, hủy cái đó giùm.",
    ],
    "ecommerce.search": [
        "Mình cần coi {item} trên ứng dụng mua sắm, tìm hộ nhé.",
        "Bạn tra mặt hàng {item} trong cửa hàng trực tuyến với.",
        "Ờ, kiếm kết quả cho món {item} bên mua sắm nghen.",
        "Cho mình xem cửa hàng trực tuyến có {item} thế nào.",
    ],
    "ecommerce.order_status": [
        "Các đơn mua sắm của tôi hiện ở bước nào rồi?",
        "Bạn kiểm tra trạng thái toàn bộ đơn hàng trực tuyến giùm mình.",
        "Mình muốn coi lại tiến độ các đơn trên ứng dụng mua sắm.",
        "Ờ, tra tình hình mấy đơn đã mua cho mình nhé.",
    ],
    "ecommerce.add_to_cart": [
        "Món {item} này mình lấy {q} cái, bỏ vào giỏ mua sắm thôi.",
        "Cho giỏ mua sắm thêm {item}, lấy đúng {q} cái nha.",
        "Mình cần {q} cái {item}, bạn thêm vô giỏ hàng trực tuyến giùm.",
        "Bỏ {q} cái {item} vào giỏ mua sắm nhé, chưa chốt đơn.",
    ],
    "ecommerce.checkout": [
        "Giỏ mua sắm đã đủ rồi, đặt giao {address}, {payment} nhé.",
        "Mua hết giỏ hiện tại giùm mình, gửi {address}, {payment}.",
        "Mình chốt đơn hàng trong giỏ, nhận ở {address} và {payment} nha.",
        "Cho thanh toán giỏ mua sắm đang có: giao {address}, {payment}.",
    ],
    "ecommerce.cancel_order": [
        "Đơn {item} đang trên đường giao ấy, mình muốn hủy.",
        "Bạn hủy giùm đơn {item} còn đang vận chuyển nhé.",
        "Mình không lấy đơn {item} đang giao nữa, hủy đơn đó nha.",
        "Cho bỏ đơn mua {item} có trạng thái đang vận chuyển.",
    ],
    "ecommerce.request_return": [
        "Mình đã nhận đơn {item} nhưng {reason}, tạo yêu cầu trả giúp.",
        "Đơn {item} giao rồi, giờ mình trả vì {reason} nhé.",
        "Bạn yêu cầu hoàn trả đơn {item} đã nhận giùm, lý do {reason}.",
        "Mình muốn trả lại hàng {item} đã giao; {reason} là lý do nha.",
    ],
    "event_tickets.search": [
        "Bạn kiếm thông tin vé cho chương trình {item} hộ mình.",
        "Mình muốn tra sự kiện {item}, mở kết quả tìm nhé.",
        "Ờ, có chương trình {item} trong mục vé sự kiện hông?",
        "Cho mình coi thông tin sự kiện mang tên {item} nghen.",
    ],
    "event_tickets.book": [
        "Chương trình {item} ấy, đặt cho mình {q} vé nhé.",
        "Mình chốt lấy {q} vé cho sự kiện {item}.",
        "Bạn mua hộ vé {item}, số lượng là {q} nha.",
        "Ờ, giữ {q} suất vé xem {item} cho mình với.",
    ],
    "stocks.get_quote": [
        "Mình cần giá hiện tại của mã {symbol}, tra hộ nhé.",
        "Bạn lấy báo giá mới của cổ phiếu {symbol} giùm mình.",
        "Ờ, cho coi mã {symbol} đang có giá thế nào.",
        "Giá niêm yết của {symbol} là bao nhiêu, xem giúp với.",
    ],
    "stocks.get_portfolio": [
        "Tài khoản mình đang nắm các mã cổ phiếu nào vậy?",
        "Bạn mở tổng danh sách cổ phiếu mình đang sở hữu nhé.",
        "Mình muốn xem từng khoản cổ phiếu đang giữ trong tài khoản.",
        "Ờ, kiểm tra danh mục chứng khoán hiện tại giùm tôi.",
    ],
    "stocks.place_order": [
        "Mã {symbol} nhé, vào lệnh {side} {q} cổ phiếu {price_kind}.",
        "Cho mình {side} đúng {q} cổ phiếu {symbol}, {price_kind} nha.",
        "Mình chốt lệnh {side} mã {symbol}: {q} cổ phiếu, {price_kind}.",
        "Ờ, đặt lệnh {side} cho {symbol}, số lượng {q} cổ phiếu {price_kind} giùm.",
    ],
    "stocks.set_price_alert": [
        "Giá {symbol} mà {direction} {price} đồng thì báo mình nhé.",
        "Bạn tạo thông báo cho {symbol} với mốc giá {direction} {price} đồng.",
        "Mình cần cảnh báo lúc cổ phiếu {symbol} {direction} {price} đồng nha.",
        "Ờ, nhớ báo khi giá mã {symbol} {direction} {price} đồng giùm.",
    ],
    "translator.translate": [
        "Câu này dịch ra tiếng {language} giùm: “{text}”.",
        "Bạn cho mình cách nói “{text}” bằng tiếng {language} nhé.",
        "Mình đang cần dịch sang tiếng {language}, nội dung là “{text}”.",
        "Ờ, chuyển sang tiếng {language} giúp nguyên câu “{text}” nha.",
    ],
    "habit_tracker.list_habits": [
        "Mình đang theo dõi những thói quen gì, mở cho xem với.",
        "Bạn lấy toàn bộ danh sách thói quen hiện có giúp mình.",
        "Cho tôi coi các thói quen được ghi trong ứng dụng nhé.",
        "Ờ, kiểm tra lại danh mục thói quen của mình nghen.",
    ],
    "habit_tracker.log": [
        "Việc {item} mình làm xong vào {day} rồi, đánh dấu giúp nhé.",
        "Ghi vào theo dõi thói quen là mình đã {item} vào {day}.",
        "Cho mình hoàn thành mục {item} của {day} nha.",
        "Ờ, ngày {day} mình đã {item}, bạn ghi nhận giùm.",
    ],
}

FAMILIES = {
    "single": ["{request}", "Nhờ bạn chút nhé. {request}", "{request} Giúp mình vậy thôi.", "Mình nhờ việc này nè. {request}"],
    "lookup_act": ["{lookup} Có thông tin rồi thì {request}", "Bạn kiểm tra trước nha. {lookup} Rồi làm tiếp: {request}", "{lookup} Dựa vào kết quả vừa xem, {request}", "Mình nhờ hai bước nhé. {lookup} Sau đó {request}"],
    "conditions": ["{lookup} Mình có điều kiện là {predicate}. Đúng vậy mới làm việc này: {request}", "{lookup} Nhớ kiểm tra xem {predicate} nhé. Nếu đúng thì {request} Sai điều kiện thì thôi.", "{lookup} Việc tiếp chỉ làm nếu {predicate}: {request}", "{lookup} Khi {predicate} thì {request} Hổng đúng vậy thì giữ nguyên nghen."],
    "multi_item": ["{request} Còn việc này nữa: {second}", "Nhờ làm đủ hai việc nha. {request} Rồi {second}", "{request} Với việc thứ hai là: {second}", "Mình nói lần lượt nhé. {request} Tiếp nữa, {second}"],
    "date_time": ["{request} Đúng ngày giờ đó giúp mình.", "Mình đã chọn thời gian rồi nhé. {request}", "{request} Nhớ theo mốc mình vừa chốt nghen.", "Giờ mình chốt nha. {request}"],
    "history_correction": ["Mình quyết định lại rồi nha. {request}", "Chốt theo yêu cầu mới này giùm mình: {request}", "Lúc nãy còn phân vân, giờ mình chọn thế này. {request}", "Khoan nghen, theo lời mình nói bây giờ nhé. {request}"],
    "mixed": ["{request} Còn một ghi chú nữa cần tạo: {second}", "Mình nhờ thêm việc khác sau đó nha. {request} Rồi {second}", "{request} Tiện làm luôn mục ghi chú này: {second}", "Có hai việc mình cần. {request} Sau đó, {second}"],
    "ask": ["{missing} Phần chưa rõ để mình trả lời thêm nhé.", "Mình còn thiếu thông tin này nè. {missing}", "{missing} Bạn hỏi lại phần đó giùm mình.", "Ờ, mình nói trước ý định nha. {missing}"],
    "empty": ["Mình chưa nhờ việc {topic} đâu, cứ để nguyên nhé.", "Chuyện {topic} mình còn nghĩ thêm, giờ đừng làm gì.", "À, {topic} để lúc khác bàn tiếp nha, hiện tại thôi.", "Mình nhắc {topic} vậy thôi chứ chưa yêu cầu xử lý.", "Giờ chưa cần tra hay đổi gì về {topic} cả.", "Việc {topic} mình chưa chốt, đừng thao tác vội nghen.", "Mình để {topic} qua một bên đã, hiện không làm gì nhé.", "Khoan chuyện {topic} lại nha, mình chưa cần giúp phần đó."],
}

root = Path("work/c-synth/banks")
added = 0
assert len(TOOLS) == 34
for path in sorted(root.glob("*.yaml")):
    bank = json.loads(path.read_text())
    for tool, phrases in bank["tools"].items():
        for phrase in TOOLS[tool]:
            if phrase not in phrases:
                phrases.append(phrase)
                added += 1
    for family, phrases in FAMILIES.items():
        bank["families"][family] = list(dict.fromkeys(bank["families"][family] + phrases))
    # Preserve prior examples; append independently authored natural compositions.
    for tool, phrases in TOOLS.items():
        if tool not in bank["tools"]:
            continue
        for family, patterns in FAMILIES.items():
            target = bank["tool_families"][tool][family]
            for i, phrase in enumerate(phrases):
                composed = patterns[i % len(patterns)].replace("{request}", phrase)
                if composed not in target:
                    target.append(composed)
    bank["c05_provenance"] = "136 new C-authored tool phrasings and 40 family frames; tool meanings only; original banks and corpus inputs not copied."
    path.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n")
print(f"Added {added} tool phrasings across 34 tools and {sum(map(len, FAMILIES.values()))} family frames per app")

"""Compile Vietnamese cards from schemas, invented probes and non-dev train counts."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from lifemate.tool_cards import schema_sha256, validate_cards

INTENTS = {
    "smart_home.get_status": "Tìm thiết bị theo phòng/tầng/loại trước chỉnh. Muốn scenes: đọc không lọc. Chỉ xem thì dừng.",
    "smart_home.light_set": "Chỉnh đèn, không phải quạt. Chỉ gửi phần muốn đổi, không tự thêm độ sáng/màu.",
    "smart_home.fan_set": "Chỉnh quạt thường; điều hoà dùng climate_set. Chỉ gửi phần muốn đổi.",
    "smart_home.climate_set": "Điều hoà: cool=lạnh, heat=sưởi, dry=hút ẩm, fan=quạt, off=tắt. Bỏ nhiệt độ nếu không nói.",
    "smart_home.switch_set": "Ổ cắm/rèm/TV. Đèn: light_set; quạt: fan_set; điều hoà: climate_set.",
    "smart_home.scene_run": "Chạy cảnh có sẵn; scenes từ get_status không lọc. Không tự tạo cảnh.",
    "bill_payment.list_bills": "Xem hoá đơn; chọn đúng bản ghi trước pay. Chỉ hỏi tiền điện/nước thì dừng sau đọc.",
    "bill_payment.pay": "Trả hoá đơn đã chọn từ list_bills; không bật thanh toán tự động. source theo nguồn người dùng chọn, không lấy số dư làm nguồn.",
    "bill_payment.schedule_autopay": "Bật/tắt tự động trả cho loại hoá đơn được yêu cầu. Thanh toán một hoá đơn hiện tại dùng pay, không dùng thao tác này.",
    "banking.get_balance": "Xem số dư; id tài khoản cho from_account_id/account_id. Chỉ xem thì không chuyển tiền.",
    "banking.list_transactions": "Xem lịch sử giao dịch; chỉ lọc account_id hoặc giới hạn số dòng khi được yêu cầu. Không phải danh sách người thụ hưởng.",
    "banking.list_beneficiaries": "Tìm người thụ hưởng đã lưu để chuyển tiền; chọn đúng bản ghi theo tên/quan hệ. Không dùng ID liên hệ thay beneficiary_id.",
    "banking.transfer": "Chuyển từ tài khoản đã chọn sang người thụ hưởng đã chọn. Tìm hai ID qua get_balance và list_beneficiaries khi chưa có; không hoán đổi số tiền giữa người nhận.",
    "banking.open_savings": "Gửi tiết kiệm từ tài khoản đã chọn; term_months là số tháng. Không dùng transfer; không tự chọn kỳ hạn hoặc số tiền.",
    "calendar.list_events": "Tìm lịch đúng khoảng ngày; events[].id cho update_event/cancel_event. Chỉ xem thì dừng.",
    "calendar.create_event": "Tạo lịch mới; sửa lịch cũ: update_event. Bỏ end/location/attendees nếu không nói.",
    "calendar.update_event": "Sửa lịch chọn từ list_events, chỉ phần cần đổi; không tạo lại sự kiện.",
    "calendar.cancel_event": "Huỷ lịch chọn từ list_events. Đổi giờ: update_event; chỉ xem thì không huỷ.",
    "contacts.search": "Tìm theo tên/quan hệ/số; bỏ query để xem tất cả. Chọn đúng người trước dùng ID.",
    "contacts.get": "Xem chi tiết liên hệ đã biết ID; tìm theo tên dùng search trước. Không sửa liên hệ khi chỉ yêu cầu xem.",
    "contacts.update": "Sửa liên hệ đã chọn; cần ít nhất phone hoặc email theo x-one-of. Giữ số điện thoại dạng chuỗi; không dùng để gửi SMS.",
    "reminders.list": "Xem nhắc việc hoặc tìm mục cần đánh dấu/xoá. reminders[].id cấp cho complete/delete; không tự thay đổi nhắc việc khi chỉ đọc.",
    "reminders.create": "Tạo lời nhắc mới có nội dung và thời điểm. repeat chỉ khi được yêu cầu lặp; không tự thêm nhắc việc phụ.",
    "reminders.complete": "Đánh dấu đã làm xong nhắc việc đã chọn; xoá hẳn dùng delete. Nếu chỉ xem thì dùng list.",
    "reminders.delete": "Xoá nhắc việc đã chọn; đánh dấu đã làm xong dùng complete. Lấy reminder_id từ list nếu chưa có.",
    "tasks.list": "Xem danh sách việc; open=chưa xong, done=đã xong. Lấy tasks[].id trước complete nếu chưa biết; không tự thêm việc.",
    "tasks.add": "Thêm việc cần làm; due và priority chỉ khi được yêu cầu. low=thấp, normal=bình thường, high=cao; không tự đặt hạn.",
    "tasks.complete": "Đánh dấu hoàn thành việc đã chọn qua tasks.list. Không tạo một việc mới chỉ để đánh dấu xong.",
    "chat_ott.list_chats": "Tìm cuộc trò chuyện/nhóm đúng tên; chats[].id cấp cho các thao tác chat_ott. Không dùng ID danh bạ thay chat_id.",
    "chat_ott.read_chat": "Đọc tin trong cuộc trò chuyện đã chọn; tra list_chats nếu chưa biết ID. Không tự gửi trả lời sau khi đọc.",
    "chat_ott.send_message": "Gửi đúng nội dung người dùng muốn tới cuộc trò chuyện đã chọn. Gửi vị trí dùng send_location, gọi thoại/video dùng call.",
    "chat_ott.send_location": "Gửi vị trí hiện tại vào cuộc trò chuyện đã chọn. Không thay bằng tin nhắn tự viết địa chỉ; chỉ xem tin dùng read_chat.",
    "chat_ott.call": "Gọi qua OTT trong cuộc trò chuyện đã chọn; video chỉ khi người dùng chọn chế độ. Gửi tin dùng send_message.",
    "sms.send": "Gửi SMS với content và một đích contact_id hoặc phone_number theo x-one-of. Tên người nhận tra contacts.search; số đã nói giữ nguyên chuỗi. Không gửi qua OTT.",
    "sms.read_recent": "Đọc SMS gần đây; chỉ lọc người hoặc limit khi cần. Tên liên hệ tra contacts.search; không tự gửi SMS trả lời.",
    "weather.get_current": "Xem thời tiết hiện tại; dự báo ngày khác dùng get_forecast. Không tự thêm địa điểm ngoài yêu cầu/ngữ cảnh.",
    "weather.get_forecast": "Xem dự báo đúng ngày yêu cầu; hôm nay/ngày mai quy về ngày từ current_time. Không truyền location nếu dùng thành phố mặc định.",
    "sys.ask_missing_info": "Chỉ hỏi required chưa biết từ yêu cầu/ngữ cảnh/đọc. Không hỏi optional hay ID đọc được.",
    "grocery.search": "Tìm món đi chợ theo lời người dùng. products[].id cấp cho add_to_cart; chỉ hỏi giá/tìm món thì không thêm giỏ hoặc đặt hàng.",
    "grocery.add_to_cart": "Thêm đúng sản phẩm và số lượng vào giỏ; product_id từ search. Chưa đặt hàng ở bước này; chỉ checkout khi yêu cầu đặt/thanh toán.",
    "grocery.checkout": "Đặt toàn bộ giỏ rồi làm trống giỏ. Chỉ thêm giỏ thì không gọi; không tự bịa address hoặc delivery_time khi người dùng không nói.",
    "recipes.search": "Tìm món hoặc nguyên liệu; servings theo số người được yêu cầu. Kết quả có ID để get/save; không tự lưu chỉ vì đang tìm công thức.",
    "recipes.get": "Xem chi tiết nguyên liệu và bước nấu của công thức đã chọn; recipe_id từ search. Không gọi save trừ khi yêu cầu lưu.",
    "recipes.save": "Lưu công thức đã chọn vào mục đã lưu; recipe_id từ search. Chỉ hỏi cách nấu thì dùng get, không tự lưu.",
    "parking.find": "Tìm bãi gần địa điểm; lots[].id dùng cho reserve. Chỉ xem bãi/giá thì không đặt chỗ; phiên đã đặt xem list_sessions.",
    "parking.list_sessions": "Xem phiên đỗ/chỗ đã đặt; sessions[].id dùng cho end_session. Không nhầm session_id với lot_id của bãi.",
    "parking.reserve": "Đặt bãi đã chọn qua find, đúng giờ bắt đầu và số giờ. lot_id là mã bãi; kết thúc phiên cũ dùng end_session.",
    "parking.end_session": "Kết thúc phiên đã chọn từ list_sessions. Cần session_id của phiên, không phải lot_id; không đặt một chỗ mới.",
    "public_transit.find_routes": "Tìm tuyến giữa điểm đi và đến; nhà lấy home_address nếu đã có. Chỉ tra cứu, không nạp tiền; giờ xe sắp tới dùng next_departures.",
    "public_transit.next_departures": "Xem chuyến kế tiếp tại stop; chỉ lọc route nếu yêu cầu tuyến cụ thể. Không dùng để tìm toàn bộ đường đi giữa hai địa điểm.",
    "public_transit.topup_card": "Nạp đúng số tiền vào thẻ đi xe khi được yêu cầu. Chỉ hỏi tuyến hoặc giờ xe thì không nạp; không tự chọn số tiền.",
    "pantry.list_items": "Xem món còn trong tủ, stock và unit. items[].id dùng cho consume; chỉ kiểm tra tồn thì không trừ đồ.",
    "pantry.consume": "Trừ lượng đã dùng của món đã chọn từ list_items. quantity theo unit của món; không phải số lượng muốn còn lại, không thêm vào giỏ.",
    "train_bus_tickets.search": "Tìm chuyến đúng điểm đi, điểm đến và ngày. type chỉ khi yêu cầu tàu/xe; trips[].id dùng cho book, không tự đặt vé khi chỉ tra cứu.",
    "train_bus_tickets.book": "Đặt số ghế trên chuyến đã chọn từ search. trip_id là chuyến, không phải mã vé cũ; chỉ tìm chuyến thì không đặt.",
    "train_bus_tickets.my_bookings": "Xem vé đã đặt; bookings[].id dùng cho cancel. Không dùng trip_id để huỷ; không tự huỷ khi chỉ xem vé.",
    "train_bus_tickets.cancel": "Huỷ vé đã chọn từ my_bookings. booking_id là mã vé đã đặt, không phải trip_id của chuyến; không mua vé thay thế nếu chưa yêu cầu.",
    "ecommerce.search": "Tìm sản phẩm trên sàn; max_price chỉ khi có trần giá. products[].id dùng cho add_to_cart; chỉ xem hàng thì không thêm giỏ.",
    "ecommerce.add_to_cart": "Thêm sản phẩm đã chọn từ search với quantity được yêu cầu. Chưa đặt đơn; chỉ checkout khi người dùng muốn đặt/thanh toán.",
    "ecommerce.checkout": "Đặt toàn bộ giỏ rồi làm trống giỏ; mặc định payment=cod. Bỏ address/payment nếu không được chỉ định; không checkout khi chỉ thêm giỏ.",
    "ecommerce.order_status": "Xem đơn hàng; không có order_id thì đọc mọi đơn gần đây. Chọn đúng orders[].id cho cancel_order/request_return; không tự thay đổi đơn.",
    "ecommerce.cancel_order": "Huỷ đơn chưa giao đã chọn từ order_status. Đơn đã giao cần request_return khi được yêu cầu trả; không nhầm mã sản phẩm với order_id.",
    "ecommerce.request_return": "Trả/hoàn tiền cho đơn đã giao đã chọn từ order_status, với reason đúng lý do. Đơn chưa giao muốn huỷ dùng cancel_order.",
    "event_tickets.search": "Tìm sự kiện theo tên/loại/địa điểm; không nói query thì liệt kê tất cả. events[].id dùng cho book; không tự đặt vé khi chỉ tìm.",
    "event_tickets.book": "Đặt đúng số vé cho sự kiện đã chọn từ search. event_id lấy events[].id; không bịa số vé hoặc đặt cho sự kiện khác.",
    "stocks.get_quote": "Xem giá theo mã cổ phiếu/chỉ số được yêu cầu. Không đặt lệnh hoặc bật cảnh báo chỉ vì vừa xem giá.",
    "stocks.get_portfolio": "Xem danh mục và số lượng đang giữ. Dùng kết quả khi yêu cầu mua/bán phụ thuộc lượng đang có; không tự giao dịch sau đọc.",
    "stocks.place_order": "Đặt lệnh mua/bán mã được yêu cầu; quantity là số cổ phiếu. price chỉ khi chỉ định giá lệnh, không tự chép giá vừa xem; đặt cảnh báo dùng set_price_alert.",
    "stocks.set_price_alert": "Bật cảnh báo mã khi chạm giá ngưỡng; above=lên trên, below=xuống dưới. Không mua/bán; không tự chọn ngưỡng hoặc chiều.",
    "translator.translate": "Dịch đúng văn bản sang ngôn ngữ đích được yêu cầu. from_lang bỏ trống nếu không chỉ định; không dịch thêm phần hướng dẫn của người dùng.",
    "habit_tracker.list_habits": "Xem thói quen và streak; habits[].id dùng cho log. Chỉ hỏi chuỗi ngày thì không tự đánh dấu đã làm.",
    "habit_tracker.log": "Ghi đã thực hiện thói quen đã chọn từ list_habits trong đúng ngày. date là ngày thực hiện, không lấy last_logged làm ngày mới.",
    "alarm.list": "Xem báo thức; alarms[].id dùng cho update/delete. Chỉ xem thì không đổi lịch.",
    "alarm.create": "Đặt báo thức mới; đổi báo thức cũ dùng update. Không nói lặp/nhãn thì bỏ repeat/label.",
    "alarm.update": "Sửa báo thức chọn từ list; chỉ gửi phần cần đổi. Tắt tạm: enabled=false; xoá hẳn: delete.",
    "alarm.delete": "Xoá báo thức chọn từ list; tắt tạm dùng update(enabled=false).",
    "notes.list": "Xem ghi chú; notes[].id dùng cho append khi muốn bổ sung, không tạo lại ghi chú cũ.",
    "notes.create": "Ghi nội dung mới; thêm vào ghi chú cũ dùng append. Không tự đặt title nếu không nói.",
    "notes.append": "Bổ sung content vào ghi chú chọn từ list; không thay thế hoặc tạo lại ghi chú.",
    "phone.call": "Gọi số đã nói hoặc liên hệ tìm bằng contacts.search; thiếu đích thì hỏi. Gọi OTT dùng chat_ott.call.",
    "phone.recent_calls": "Xem lịch sử gọi; chỉ cuộc nhỡ: missed_only=true. Không tự gọi lại sau đọc.",
    "email.list": "Tìm thư; emails[].id dùng cho read/reply/archive. Chưa đọc: unread_only=true; không tự trả lời.",
    "email.read": "Đọc thư đã chọn từ list. Đọc khác với trả lời (reply) hay lưu trữ (archive).",
    "email.send": "Gửi thư mới; chỉ soạn nháp dùng create_draft. to/cc là địa chỉ email, không phải contact_id.",
    "email.create_draft": "Lưu nháp chưa gửi; yêu cầu gửi dùng send. to/cc là địa chỉ email, không phải contact_id.",
    "email.reply": "Trả lời thư đã chọn từ list, đúng body yêu cầu; thư mới dùng send.",
    "email.archive": "Thao tác trên thư chọn từ list: archive=lưu trữ, delete=xoá. Chỉ xem nội dung dùng read.",
    "ewallet.get_balance": "Xem tiền trong ví, không phải tài khoản ngân hàng; không tự chuyển tiền sau đọc.",
    "ewallet.transfer": "Chuyển tiền ví tới số điện thoại hoặc contacts.search[].id. Thiếu đích thì hỏi; nạp SIM dùng topup_mobile.",
    "ewallet.topup_mobile": "Nạp tiền cho số điện thoại, không chuyển vào ví người nhận; chuyển ví dùng transfer.",
    "ewallet.pay_qr": "Trả QR của quán: lấy merchant_id từ food_delivery.list_restaurants, không lấy id quán.",
    "gold_price.get_price": "Xem giá vàng: sjc=vàng miếng, ring=vàng nhẫn, world=thế giới. Không nói loại: bỏ type.",
    "fuel_price.get_price": "Xem giá nhiên liệu: ron95=xăng95, e5=xăngE5, diesel=dầu. Không nói loại: bỏ type.",
    "maps.search_place": "Tìm nơi theo tên/loại; chọn kết quả phù hợp. places[].id cho save_place; hỏi đường dùng get_route.",
    "maps.get_route": "Xem đường/thời gian, không đặt xe. Nhà/công ty lấy home_address/work_address; bỏ mode nếu không nói.",
    "maps.save_place": "Lưu địa điểm chọn từ search_place với label đã nói; chỉ hỏi đường không lưu.",
    "food_delivery.list_restaurants": "Chọn quán; restaurants[].id cho get_menu/place_order, merchant_id cho ewallet.pay_qr.",
    "food_delivery.get_menu": "Xem món của quán chọn từ list_restaurants; lấy item_id cho place_order. Không tự đặt.",
    "food_delivery.order_history": "Xem đơn cũ; orders[].id dùng cho cancel_order nếu muốn huỷ, không phải restaurant_id.",
    "food_delivery.place_order": "Đặt món ở quán chọn từ list_restaurants; items lấy mã món và lượng từ get_menu/yêu cầu.",
    "food_delivery.cancel_order": "Huỷ đơn đang chờ chọn từ order_history; chỉ xem đơn không gọi huỷ.",
    "ride_hailing.get_quotes": "Hỏi giá/thời gian đón; không đặt xe. Muốn đặt dùng book với điểm đón, đến và loại xe.",
    "ride_hailing.book": "Đặt xe; chỉ hỏi giá dùng get_quotes. Nhà/công ty lấy profile; đặt ngay bỏ schedule_time.",
    "ride_hailing.cancel": "Huỷ chuyến chọn từ get_ride; không nhầm ride_id với loại xe. Chỉ xem chuyến không huỷ.",
    "ride_hailing.get_ride": "Xem chuyến hiện tại khi chưa có ID; ride.id dùng cho cancel. Không tự đặt chuyến mới.",
    "flights.search": "Tìm chuyến theo nơi đi/đến/ngày; flights[].id cho book. Chỉ tra vé không đặt.",
    "flights.book": "Đặt số khách trên chuyến chọn từ search; seat_class chỉ khi được yêu cầu. Huỷ vé dùng cancel.",
    "flights.my_bookings": "Xem vé đã đặt; bookings[].id dùng cho cancel/check_in, không dùng flight_id.",
    "flights.cancel": "Huỷ vé chọn từ my_bookings; booking_id là vé, không phải chuyến bay.",
    "flights.check_in": "Làm thủ tục vé chọn từ my_bookings; không đặt thêm vé bằng book.",
    "shopping_list.get": "Xem danh sách cần mua; items[].id dùng cho check/remove. Không phải giỏ hàng để checkout.",
    "shopping_list.add": "Ghi món cần mua, chưa mua hay đặt hàng. Không nói lượng: bỏ quantity (mặc định 1).",
    "shopping_list.remove": "Xoá món chọn từ get; đánh dấu đã mua dùng check, không dùng remove.",
    "shopping_list.check": "Đánh dấu đã mua món chọn từ get; xoá hẳn dùng remove. Không đặt đơn hàng.",
    "music.list_tracks": "Tìm bài/playlist; tracks[].id hoặc playlists[].id cho play. Chỉ xem thư viện không phát.",
    "music.play": "Phát bài hoặc playlist chọn từ list_tracks; không truyền tên thay ID. Tiếp tục bài đang dừng dùng control.",
    "music.control": "Điều khiển nhạc đang phát; pause=dừng, resume=tiếp, next/previous=đổi bài. volume cần mức âm lượng.",
    "music.add_to_playlist": "Thêm bài vào playlist: hai ID từ list_tracks. Không gọi play trừ khi yêu cầu phát.",
    "tv.guide": "Xem lịch/kênh; channels cho tune, programs[].id cho record. Chỉ hỏi lịch không chuyển kênh.",
    "tv.tune": "Chọn channel có trong guide; tự bật TV. Chỉ bật/tắt/âm lượng dùng control.",
    "tv.control": "Điều khiển TV: on=bật, off=tắt, mute=tắt tiếng. volume cần mức âm lượng; đổi kênh dùng tune.",
    "tv.record": "Ghi hình chương trình chọn từ guide; program_id là mã chương trình, không phải tên kênh.",
}

PARAMS = {
    "side": "buy=mua; sell=bán theo yêu cầu.",
    "direction": "above=vượt lên ngưỡng; below=xuống dưới ngưỡng.",
    "source": "bank=ngân hàng; ewallet=ví điện tử, theo nguồn được yêu cầu.",
    "to_lang": "Mã đích ISO 639-1: en, vi, ja, ko, zh, fr theo yêu cầu.",
    "from_lang": "Mã nguồn ISO 639-1; bỏ nếu không nói để tự nhận diện.",
    "tool_name": "Tên app.tool còn thiếu thông tin.",
    "params": "Tên các required còn thiếu theo schema.",
}


def param_text(name, spec, required):
    description = spec.get("description", "")
    if spec.get("x-ref"):
        # The organiser already names the supplying read and reference table.
        return ""
    elif name in {"to", "cc"} and spec.get("type") == "array":
        text = "Địa chỉ email đã nói hoặc contacts.search[].email."
    elif name == "payment" and spec.get("enum"):
        meanings = {
            "cod": "trả khi nhận",
            "cash": "tiền mặt",
            "ewallet": "ví",
            "bank": "ngân hàng",
        }
        text = "; ".join(k + "=" + meanings[k] for k in spec["enum"]) + "."
    elif name in PARAMS:
        text = PARAMS[name]
    elif "ISO-8601" in description or spec.get("format") == "date-time":
        text = "Quy giờ theo current_time/timezone."
    elif "YYYY-MM-DD" in description or spec.get("format") == "date":
        text = "Quy ngày theo current_time."
    elif spec.get("type") == "integer" or spec.get("x-match") == "fuzzy":
        text = ""
    elif name in ["phone", "phone_number"]:
        text = "Giữ chuỗi, cả số 0 đầu."
    elif spec.get("enum"):
        text = ""
    else:
        text = ""
    if not required and "Bỏ" not in text and "bỏ" not in text:
        text += " Bỏ nếu không nói."
    if len(text) > 80:
        raise ValueError("Parameter text over budget: " + name)
    return text.strip()


def build(root, evidence, fixtures, scope):
    priority = {x[0] for x in evidence["priority_apps"][:11]}
    new = set(fixtures["tools"])
    public_names = {
        t["name"]
        for a in json.loads(
            (root / "public_test/public_test_tools_catalog.json").read_text()
        )["apps"]
        for t in a["tools"]
    }
    cards = {}
    for split in ["train", "public_test"]:
        path = root / split / (split + "_tools_catalog.json")
        catalog = json.loads(path.read_text())
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        for app in catalog["apps"]:
            if scope == "pilot" and app["id"] not in priority:
                continue
            for t in app["tools"]:
                schema = t["parameters"]
                name = t["name"]
                if (
                    scope == "full"
                    and name not in public_names
                    and app["id"] not in priority
                ):
                    continue
                key = (name, schema_sha256(schema))
                if key in cards:
                    continue
                text = INTENTS.get(
                    name, "Dùng khi cần " + t["description"].rstrip(".") + "."
                )
                missing = [
                    k
                    for k in schema.get("required", [])
                    if not schema.get("properties", {}).get(k, {}).get("x-ref")
                ]
                if missing and name != "sys.ask_missing_info":
                    text += " Thiếu " + ", ".join(missing) + ": hỏi."
                if len(text) > 400:
                    raise ValueError("Tool text over budget: " + name)
                sources = ["catalog:" + split + ":" + digest]
                if name in new:
                    sources += ["invented-ToolEnv:50-C-blueprints; tool=" + name]
                stats = evidence["conventions"].get(name)
                if stats and stats["preceding_reads_ge90pct"]:
                    sources += [
                        "non-dev-train:preceding-read>=90%;n="
                        + str(stats["occurrences"])
                    ]
                cards[key] = {
                    "tool": name,
                    "schema_sha256": key[1],
                    "text": text,
                    "params": {
                        k: text
                        for k, v in schema.get("properties", {}).items()
                        if (text := param_text(k, v, k in schema.get("required", [])))
                    },
                    "sources": sources,
                }
    return validate_cards([cards[k] for k in sorted(cards)])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--train-evidence", type=Path, required=True)
    p.add_argument("--fixture-evidence", type=Path, required=True)
    p.add_argument("--scope", choices=["pilot", "full"], required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Cards are immutable; use a new version path")
    cards = build(
        args.data_root,
        json.loads(args.train_evidence.read_text()),
        json.loads(args.fixture_evidence.read_text()),
        args.scope,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(cards, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                "cards": len(cards),
                "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()

import json
from pathlib import Path
# Authored here from tool meanings; no example corpus is read by this writer.
STEMS = {
'grocery.search': ['Tìm giúp mình {item} trong cửa hàng thực phẩm','Bên đi chợ có bán {item} hông, xem thử','Mình muốn xem các loại {item} đang bán','Tra cho tôi món {item} bên đi chợ','Kiếm {item} trong ứng dụng đi chợ giùm'],
'grocery.add_to_cart': ['Thêm {q} hộp {item} vào giỏ đi chợ','Cho vào giỏ thực phẩm {q} hộp {item}','Mình lấy {q} hộp {item}, mới bỏ giỏ thôi','Bỏ giùm {q} hộp {item} vô giỏ hàng đi chợ','Giỏ đi chợ thêm {item}, số lượng {q} hộp'],
'grocery.checkout': ['Chốt giỏ đi chợ hiện tại, giao đến {address}{delivery}','Đặt toàn bộ giỏ thực phẩm gửi về {address}{delivery}','Mình chốt đơn đi chợ, địa chỉ {address}{delivery}','Thanh toán giỏ đi chợ giùm, nơi nhận {address}{delivery}','Cho giao giỏ đi chợ đang có tới {address}{delivery}'],
'recipes.search': ['Tìm công thức {item} cho {q} người ăn','Mình nấu {item} cho {q} người, tra nguyên liệu giùm','Xem cách chuẩn bị nguyên liệu món {item}, khẩu phần {q} người','Kiếm công thức nấu {item} với {q} suất','Tra món {item}, tính nguyên liệu cho {q} người'],
'recipes.get': ['Cho mình xem đầy đủ cách nấu {item}','Mở chi tiết công thức {item} giùm','Xem từng bước làm món {item}','Mình cần toàn bộ hướng dẫn món {item}','Lấy phần hướng dẫn chi tiết của món {item}'],
'recipes.save': ['Lưu công thức {item} cho mình','Cất công thức món {item} vào mục đã lưu','Mình muốn giữ lại công thức {item}','Đánh dấu lưu món {item} trong ứng dụng công thức','Cho {item} vào bộ công thức đã lưu của mình'],
'parking.find': ['Tìm bãi gửi xe gần {place}','Quanh {place} có bãi đỗ mô, xem giùm','Tra chỗ đậu xe ở khu {place}','Mình đang tìm bãi xe quanh {place}','Xem các bãi đỗ gần khu vực {place}'],
'parking.list_sessions': ['Xem danh sách phiên gửi xe của mình','Liệt kê các lượt đỗ xe đang có','Mở các phiên đậu xe cho tôi coi','Mình muốn coi lại những phiên gửi xe','Tra danh sách lượt đậu xe của tôi'],
'parking.reserve': ['Đặt bãi {place}, bắt đầu {when}, giữ {q} giờ','Giữ chỗ ở bãi {place} từ {when} trong {q} giờ','Mình cần đậu xe ở {place} lúc {when}, đặt {q} giờ','Cho đặt chỗ bãi {place} vào {when} với thời lượng {q} giờ','Đăng ký gửi xe bãi {place} từ {when}, tổng {q} giờ'],
'parking.end_session': ['Kết thúc phiên đỗ tại {place} đang đặt','Cho dừng phiên gửi xe đã đặt ở {place}','Mình xong rồi, đóng phiên đậu xe tại {place}','Kết thúc lượt gửi xe đã đặt tại bãi {place}','Đóng phiên đỗ đang đặt ở bãi {place} giùm'],
'public_transit.find_routes': ['Tìm tuyến công cộng từ {origin} tới {destination}','Đi từ {origin} sang {destination} bằng xe buýt thì đi tuyến mô','Tra đường xe buýt {origin} đến {destination}','Mình muốn đi công cộng từ {origin} tới {destination}, xem tuyến giùm','Xem những tuyến nối {origin} với {destination}'],
'public_transit.next_departures': ['Xem chuyến sắp rời trạm {origin}','Trạm {origin} sắp có chuyến nào, tra giùm','Cho mình lịch khởi hành gần nhất ở {origin}','Tìm những lượt xe buýt sắp chạy tại {origin}','Mình chờ ở {origin}, xem các chuyến sắp tới'],
'public_transit.topup_card': ['Nạp {amount} đồng vào thẻ xe buýt','Bỏ thêm {amount} đồng vô thẻ giao thông','Mình muốn nạp thẻ giao thông {amount} đồng','Nạp tiền thẻ đi lại giúp tôi, {amount} đồng','Cho thẻ công cộng thêm {amount} đồng'],
'pantry.list_items': ['Xem tủ bếp còn những món gì','Liệt kê đồ đang có trong tủ bếp','Mở danh sách nguyên liệu trong tủ giùm','Coi tồn kho tủ bếp của mình','Kiểm tra số đồ ăn còn trong tủ bếp'],
'pantry.consume': ['Ghi mình đã dùng {q} gói {item} trong tủ','Trừ {q} gói {item} vừa dùng khỏi tủ bếp','Mình nấu hết {q} gói {item}, cập nhật tủ bếp','Bớt trong tủ {q} gói {item} vì đã dùng rồi','Cập nhật phần {item} đã dùng là {q} gói'],
' train_bus_tickets.search'.strip(): ['Tìm {vehicle} từ {origin} đến {destination} đi {day}','Tra chuyến {vehicle} {origin} tới {destination} vào {day}','Mình muốn xem {vehicle} đi {destination} từ {origin} ngày {day}','Kiếm chuyến {vehicle} khởi hành {day}, từ {origin} sang {destination}','Xem có {vehicle} nào từ {origin} tới {destination} ngày {day}'],
' train_bus_tickets.book'.strip(): ['Đặt {q} chỗ {vehicle} từ {origin} đi {destination} vào {day}','Mình lấy {q} vé {vehicle} {origin} tới {destination}, ngày {day}','Giữ {q} chỗ trên {vehicle} đi {destination} từ {origin} ngày {day}','Mua giùm {q} vé {vehicle} cho ngày {day}, tuyến {origin} đến {destination}','Cho mình đặt {q} ghế {vehicle} {origin} đi {destination} vào {day}'],
' train_bus_tickets.my_bookings'.strip(): ['Xem danh sách vé tàu xe đã đặt','Mở các vé tàu và xe của mình','Cho tôi coi những lượt đặt vé tàu xe','Tra các vé tàu xe mình đang có','Liệt kê đặt chỗ tàu xe của tôi'],
' train_bus_tickets.cancel'.strip(): ['Hủy vé tàu xe đang xác nhận duy nhất của tôi','Bỏ lượt đặt vé tàu xe đang xác nhận duy nhất giùm','Mình hủy cái vé tàu xe đang xác nhận duy nhất','Cho hủy đặt chỗ tàu xe duy nhất đang xác nhận','Vé tàu xe đang xác nhận chỉ có một, hủy giúp tôi'],
'ecommerce.search': ['Tìm {item} trong ứng dụng mua sắm','Tra sản phẩm {item} bên mua sắm trực tuyến','Mình muốn xem mặt hàng {item} trên ứng dụng','Kiếm {item} ở chỗ mua sắm online giùm','Xem bên mua sắm có {item} nào'],
'ecommerce.order_status': ['Xem tình trạng các đơn mua sắm của mình','Tra giúp các đơn hàng mua sắm đang ra sao','Mở danh sách đơn đặt hàng mua sắm','Mình cần coi trạng thái các đơn mua sắm','Cho xem đơn mua sắm nào đang có'],
'ecommerce.add_to_cart': ['Thêm {q} cái {item} vào giỏ mua sắm','Bỏ giùm {q} cái {item} vô giỏ hàng online','Mình lấy {q} cái {item}, chỉ thêm vào giỏ mua sắm','Cho giỏ mua sắm thêm {item}, số lượng {q} cái','Đưa {q} cái {item} vào giỏ mua sắm giúp mình'],
'ecommerce.checkout': ['Chốt giỏ mua sắm, giao {address}, {payment}','Đặt toàn bộ giỏ hàng online đến {address}, {payment}','Cho thanh toán giỏ mua sắm hiện tại, gửi {address}, {payment}','Giỏ mua sắm đã xong, chốt giao tới {address} và {payment}','Mình chốt đơn mua sắm ở giỏ, địa chỉ {address}, {payment}'],
'ecommerce.cancel_order': ['Hủy đơn {item} đang vận chuyển','Mình muốn bỏ đơn mua {item} đang giao','Đơn {item} đang trên đường thì hủy giùm','Cho hủy đơn {item} đang ở trạng thái vận chuyển','Hủy giúp cái đơn {item} đang được chuyển đi'],
'ecommerce.request_return': ['Yêu cầu trả đơn {item} đã nhận vì {reason}','Mình muốn trả món {item} đã giao, do {reason}','Tạo yêu cầu hoàn trả đơn {item} đã nhận, lý do {reason}','Đơn {item} tới rồi nhưng {reason}, cho trả hàng','Làm yêu cầu trả lại {item} đã giao vì {reason}'],
'event_tickets.search': ['Tìm chương trình {item}','Tra sự kiện tên {item} cho mình','Mình muốn xem thông tin {item} bên vé sự kiện','Kiếm chương trình {item} trong ứng dụng vé','Xem sự kiện {item} giùm tôi'],
'event_tickets.book': ['Đặt {q} vé chương trình {item}','Mua giùm {q} vé sự kiện {item}','Mình lấy {q} vé xem {item}','Cho đặt vé {item}, số lượng {q}','Giữ cho mình {q} vé của chương trình {item}'],
'stocks.get_quote': ['Xem giá cổ phiếu {symbol}','Tra giá mã {symbol} giùm','Mã {symbol} hiện giá bao nhiêu, xem giúp','Cho mình báo giá cổ phiếu {symbol}','Mình muốn biết giá đang có của mã {symbol}'],
'stocks.get_portfolio': ['Xem danh mục cổ phiếu của tôi','Mở danh sách cổ phiếu tôi nắm giữ','Tra các khoản cổ phiếu đang giữ','Cho mình xem số cổ phiếu trong danh mục','Mình đang giữ những cổ phiếu gì, kiểm tra giùm'],
'stocks.place_order': ['Đặt {side} {q} cổ phiếu {symbol} {price_kind}','Mình muốn {side} {q} cổ phiếu mã {symbol} {price_kind}','Cho lệnh {side} mã {symbol}, số lượng {q} cổ phiếu, {price_kind}','Vào lệnh {side} {q} cổ phiếu của {symbol} {price_kind}','Thực hiện lệnh {side} cổ phiếu {symbol}, {q} cổ phiếu, {price_kind}'],
'stocks.set_price_alert': ['Báo khi mã {symbol} {direction} {price} đồng','Đặt cảnh báo giá {symbol} {direction} {price} đồng','Mình muốn nhận báo giá khi {symbol} {direction} {price} đồng','Tạo báo động cho mã {symbol} lúc giá {direction} {price} đồng','Nhắc mình khi cổ phiếu {symbol} có giá {direction} {price} đồng'],
'translator.translate': ['Dịch câu “{text}” sang tiếng {language}','Câu “{text}” nói bằng tiếng {language} thế nào, dịch giùm','Chuyển nguyên câu “{text}” qua tiếng {language}','Mình cần bản tiếng {language} của câu “{text}”','Dịch giúp đoạn “{text}”, ngôn ngữ đích là tiếng {language}'],
'habit_tracker.list_habits': ['Xem các thói quen mình đang theo dõi','Liệt kê thói quen trong ứng dụng theo dõi','Mở danh sách thói quen cho tôi coi','Tra những thói quen đang có của tôi','Mình muốn xem danh sách việc tập thành thói quen'],
'habit_tracker.log': ['Đánh dấu đã {item} vào {day}','Ghi nhận mình hoàn thành {item} ngày {day}','Mình đã {item} vào {day}, cập nhật thói quen giùm','Đánh dấu thói quen {item} xong rồi, ngày {day}','Cho ghi việc {item} đã hoàn tất vào {day}'],
}
# Four spoken frames per five independently written tool formulations = 20.
FRAMES = ['{s} nha.','Ờ, {s} giùm mình nhé.','À, {s} nghen.','{s} dùm tôi với.']
FAMILIES = {
'single':['{request}','Giúp mình việc này: {request}','Mình cần một việc thôi: {request}','Làm giúp tôi nhé: {request}','{request} Vậy là đủ rồi.'],
'lookup_act':['{lookup} Rồi {request}','{lookup} Xong thì {request}','{lookup} Sau khi xem được thì {request}','Trước tiên {lookup} Tiếp đó {request}','{lookup} Kế đến {request}'],
'conditions':['{lookup} Nếu {predicate} thì {request} Không đúng thì thôi.','{lookup} Chỉ khi {predicate} mới làm: {request}','{lookup} Thỏa điều kiện {predicate} thì {request} Còn không thì để nguyên.','{lookup} Hễ {predicate} thì {request} Hổng thỏa thì đừng làm.','{lookup} Tôi chỉ muốn {request} với điều kiện {predicate}.'],
'multi_item':['{request} Đồng thời {second}','{request} Với lại {second}','Làm cả hai việc này: {request} Và {second}','{request} Xong làm thêm việc nữa: {second}','Nhờ bạn làm lần lượt: {request} Tiếp theo {second}'],
'date_time':['{request}','Nhớ đúng mốc thời gian này: {request}','{request} Cứ theo ngày giờ vừa nói nhé.','Mình chốt thời gian rồi: {request}','{request} Đừng đổi ngày giờ nha.'],
'history_correction':['À mình sửa lại nhé: {request}','Ý mình là thế này: {request}','Khoan, chốt theo lời này nha: {request}','Rứa thì mình quyết định: {request}','Mình nói lại cho rõ: {request}'],
'mixed':['{request} Rồi {second}','{request} Thêm việc ở ghi chú nữa: {second}','Làm xong việc này: {request} Sau đó {second}','{request} Với lại giúp thêm: {second}','{request} Tiện thể {second}'],
'ask':['{missing}','{missing} Mình chưa quyết định phần còn thiếu.','Ờ, {missing}','{missing} Chưa chốt được hết đâu nhé.','À, {missing}'],
'empty':['Chuyện {topic} thôi để sau, giờ chưa làm gì cả.','Mình chỉ nhắc tới {topic}, hổng yêu cầu thao tác nha.','Về {topic} thì khoan đã, đừng gọi hay thay đổi gì lúc này.','Chưa cần làm gì với {topic} đâu, mình đang suy nghĩ.','Việc {topic} tính sau nghen, hiện tại để nguyên hết.'],
}
out=Path('work/c-synth/banks'); out.mkdir(parents=True,exist_ok=True)
for app in sorted({x.split('.')[0] for x in STEMS}):
 tools={t:[f.format(s=s[0].lower()+s[1:]) for s in ss for f in FRAMES] for t,ss in STEMS.items() if t.startswith(app+'.')}
 families={k:[f.format(s=s[0].lower()+s[1:]) for s in ss for f in FRAMES] for k,ss in FAMILIES.items()}
 # JSON is a YAML 1.2 subset; no third-party parser is required.
 data={'provenance':'C authored; catalog meanings only; no train sentences copied','tools':tools,'families':families,
       'tool_families':{t:{f:[pat.replace('{request}',phrase) for phrase,pat in zip(phrases,patterns)] for f,patterns in families.items()} for t,phrases in tools.items()}}
 (out/(app+'.yaml')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
print(len(STEMS),'tools',sum(len(v)*4 for v in STEMS.values()),'tool phrasings; 20 per family/app; matrix materialized')

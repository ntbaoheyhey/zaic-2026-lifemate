"""Independent C wording from catalog semantics only; no corpus reads."""
import json
from pathlib import Path

VARIANTS = {
'grocery': ('grocery.add_to_cart','product_id',[
'Cho {q} hộp vào giỏ đi chợ, mình chưa nói món nào.',
'Mình muốn mua {q} hộp thực phẩm nhưng chưa chọn loại.',
'Giỏ đi chợ cần thêm {q} hộp, tên món để mình nghĩ đã.',
'Bỏ giúp {q} hộp vào giỏ thực phẩm nhé, món cụ thể mình chưa chốt.',
'Mình lấy {q} hộp bên đi chợ, còn mặt hàng thì chưa biết chọn gì.',
'Thêm {q} hộp thực phẩm cho mình, mình chưa nêu tên sản phẩm.',
'Bên đi chợ ấy, cho vào giỏ {q} hộp; đợi mình nói rõ món.',
'Mình định lấy {q} hộp, chưa quyết định loại thực phẩm cần mua.',
'Cho mình thêm đồ vào giỏ đi chợ, số lượng {q} hộp mà chưa có tên món.',
'Mình đã chốt {q} hộp, còn loại hàng đi chợ thì vẫn phân vân.',
]),
'parking': ('parking.reserve','from_time',[
'Đặt bãi {place} trong {q} giờ, lúc bắt đầu thì mình chưa chọn.',
'Mình muốn giữ chỗ bãi {place} {q} giờ nhưng chưa biết đến khi nào.',
'Cho đặt {q} giờ ở bãi {place}; ngày giờ bắt đầu mình còn tính.',
'Bãi {place} nhé, mình gửi {q} giờ, còn thời điểm tới chưa xác định.',
'Giữ chỗ gửi xe ở {place} {q} giờ, mình chưa nói mốc bắt đầu.',
'Mình chọn bãi {place} và thời lượng {q} giờ, còn thiếu ngày giờ đến.',
'Đặt chỗ bãi {place} giúp mình {q} giờ, mình chưa quyết định giờ tới.',
'Cho mình gửi xe {q} giờ tại {place}, hôm nào và lúc mấy giờ thì chưa chốt.',
'Mình cần chỗ ở bãi {place} trong {q} giờ; thời gian bắt đầu để mình xem lại.',
'Bãi {place}, thời lượng {q} giờ, mình chưa chọn được ngày giờ nhận chỗ.',
]),
'pantry': ('pantry.consume','item_id',[
'Trừ {q} gói trong tủ bếp giúp mình, chưa nói tên món đâu.',
'Mình đã dùng {q} gói, cần cập nhật tủ bếp nhưng chưa chọn nguyên liệu nào.',
'Bớt {q} gói khỏi tủ dự trữ, loại gì thì mình còn chưa ghi rõ.',
'Tủ bếp cần giảm {q} gói, mình chưa xác định món cần giảm.',
'Cập nhật đã tiêu thụ {q} gói nhé, mình chưa nêu tên nguyên liệu.',
'Mình dùng hết {q} gói trong tủ bếp, tên món để mình nhớ lại.',
'Ghi nhận đã lấy {q} gói khỏi tủ, món nào mình chưa chốt.',
'Trừ giùm {q} gói dự trữ, mình mới nói số lượng chứ chưa nói loại.',
'Mình cần cập nhật lượng đã dùng là {q} gói, chưa cho bạn biết món nào.',
'Bớt kho tủ bếp {q} gói giúp mình, còn tên mặt hàng đang thiếu.',
]),
 'train_bus_tickets': ('train_bus_tickets.search','date',[
'Tìm {vehicle} từ {origin} tới {destination}, mình chưa chọn ngày đi.',
'Mình cần {q} chỗ {vehicle} tuyến {origin} đến {destination}, ngày nào thì chưa chốt.',
'Đặt {q} vé {vehicle} đi {destination} từ {origin}, nhưng mình chưa có ngày khởi hành.',
'Cho tìm chuyến {vehicle} {origin} đi {destination}; mình chưa nói ngày cụ thể.',
'Tuyến {origin} tới {destination} bằng {vehicle} nhé, ngày đi để mình xem lại.',
'Mình muốn đi {vehicle} từ {origin} sang {destination}, chưa xác định ngày lên đường.',
'Tìm cho mình {vehicle} {origin} đến {destination}, lịch ngày đi còn bỏ ngỏ.',
'Mình lấy {q} ghế {vehicle} từ {origin} tới {destination}, còn thiếu ngày đi.',
'Kiếm chuyến {vehicle} đi {destination}, xuất phát từ {origin}, mình chưa quyết ngày.',
'Cho mình xem {vehicle} chạy từ {origin} đến {destination}, ngày khởi hành chưa chọn được.',
]),
'ecommerce': ('ecommerce.add_to_cart','product_id',[
'Thêm {q} cái vào giỏ mua sắm, tên sản phẩm mình chưa chọn.',
'Mình muốn lấy {q} cái trên cửa hàng online, còn loại nào thì chưa chốt.',
'Bỏ {q} cái vô giỏ hàng trực tuyến giúp mình, chưa nói cụ thể món gì.',
'Giỏ mua sắm cần thêm {q} cái, tên hàng để mình nghĩ đã.',
'Mình chọn số lượng {q} cái rồi, còn sản phẩm mua sắm thì chưa xác định.',
'Cho vào giỏ online {q} cái, món nào mình chưa quyết.',
'Mình muốn thêm {q} cái bên mua sắm nhưng chưa gửi tên mặt hàng.',
'Bỏ giỏ mua sắm số lượng {q} cái, mình còn thiếu tên sản phẩm.',
'Cần thêm đồ vào giỏ online, {q} cái nhé; loại hàng thì mình chưa nói.',
'Mình lấy {q} cái, cho vào giỏ mua sắm, chờ mình chốt món cụ thể.',
]),
'event_tickets': ('event_tickets.book','event_id',[
'Đặt {q} vé sự kiện giúp mình, mình chưa chọn chương trình.',
'Mình muốn lấy {q} vé xem biểu diễn nhưng chưa chốt sự kiện nào.',
'Cho giữ {q} vé, tên chương trình để mình tính đã.',
'Mình chốt số lượng {q} vé sự kiện, còn tên buổi diễn đang thiếu.',
'Lấy {q} vé xem chương trình giúp mình, mình chưa nói chương trình gì.',
'Mình muốn mua {q} vé biểu diễn, chưa quyết định buổi nào.',
'Giữ giùm {q} suất vé sự kiện, mình còn phân vân tên chương trình.',
'Mình định đặt {q} vé, phần sự kiện cụ thể mình chưa chọn được.',
'Cho mua {q} vé xem sự kiện, chưa có tên buổi biểu diễn nhé.',
'Mình cần {q} vé cho một chương trình, còn chương trình nào thì chưa chốt.',
]),
'stocks': ('stocks.place_order','symbol',[
'Đặt lệnh {side} {q} cổ phiếu theo giá thị trường, mình chưa chọn mã.',
'Mình muốn {side} {q} cổ phiếu, mã nào thì mình chưa chốt.',
'Vào lệnh thị trường {side} {q} cổ phiếu, còn thiếu mã chứng khoán.',
'Mình chốt {side} {q} cổ phiếu rồi, nhưng chưa nói mã cụ thể.',
'Cho {side} {q} cổ phiếu theo giá thị trường, mình còn phân vân mã nào.',
'Lệnh {side} số lượng {q} nhé, mã cổ phiếu để mình xem đã.',
'Mình cần {side} {q} cổ phiếu ở giá thị trường, chưa xác định mã.',
'Nhờ đặt lệnh {side} {q} cổ phiếu, tên mã mình chưa gửi.',
'Mình muốn giao dịch {side} {q} cổ phiếu nhưng chưa quyết mã nào.',
'Cho mình lệnh {side} {q} cổ phiếu thị trường, mã chứng khoán chưa chọn.',
]),
'translator': ('translator.translate','text',[
'Dịch sang tiếng Anh giúp mình, mình chưa gửi nội dung cần dịch.',
'Mình muốn dịch ra tiếng Anh, còn câu cụ thể thì chưa nói.',
'Chuyển nội dung sang tiếng Anh nhé, mình còn thiếu đoạn gốc.',
'Cho mình bản dịch tiếng Anh, nhưng mình chưa đưa văn bản.',
'Mình chọn tiếng Anh rồi, đoạn cần dịch để mình tìm lại.',
'Dịch giùm sang tiếng Anh, nội dung gốc mình chưa có ở đây.',
'Mình cần dịch một câu ra tiếng Anh, chưa gửi câu đó cho bạn.',
'Chuyển giúp một đoạn thành tiếng Anh, mình chưa nêu đoạn nào.',
'Tiếng đích là tiếng Anh nhé, còn lời cần dịch mình chưa cung cấp.',
'Mình nhờ dịch sang tiếng Anh, câu văn cụ thể vẫn đang thiếu.',
]),
'habit_tracker': ('habit_tracker.log','habit_id',[
'Ghi nhận thói quen đã xong vào {day}, tên thói quen mình chưa nói.',
'Mình hoàn thành một thói quen {day}, chưa chọn mục nào để đánh dấu.',
'Đánh dấu đã làm {day} trong thói quen, còn tên việc thì mình chưa chốt.',
'Mình muốn ghi hoàn thành thói quen ngày {day}, chưa nêu hoạt động cụ thể.',
'Cập nhật một thói quen đã xong vào {day}, mình còn thiếu tên mục.',
'Cho ghi nhận hoàn thành {day}, thói quen nào thì mình chưa chọn.',
'Mình đã xong một việc trong theo dõi thói quen vào {day}, tên việc để mình nghĩ đã.',
'Nhờ đánh dấu một thói quen đã thực hiện {day}, mình chưa nói rõ thói quen gì.',
'Mình muốn log thói quen ngày {day}, nhưng mục cần ghi nhận chưa xác định.',
'Ghi đã hoàn thành thói quen {day}, còn tên thói quen mình chưa gửi.',
]),
}
EMPTY = [
'Thông tin về {topic} mình đã nghe rồi, giờ không cần làm gì thêm.',
'Mình mới hỏi chuyện {topic} cho biết, lúc này chưa yêu cầu thao tác.',
'Cứ tạm giữ mọi thứ về {topic} nguyên như đang có, mình chưa chốt việc.',
'Phần {topic} mình tự xử lý sau, hiện đừng gọi công cụ nhé.',
'Mình đang kể chuyện {topic} thôi, không có yêu cầu hành động nào.',
'Khoan xử lý {topic}, mình cần nghĩ thêm và chưa ra lệnh gì.',
'Bây giờ chỉ dừng lại ở việc nói chuyện {topic}, chưa làm gì cả.',
'Chỗ {topic} mình biết vậy đã, đừng tìm hay cập nhật thêm.',
'Mình chưa muốn mở hay thay đổi {topic} trong lúc này.',
'Tạm thời mọi mục {topic} giữ nguyên, chưa cần bạn thực hiện việc nào.',
'Mình đang bàn ý tưởng về {topic}, chưa nhờ bạn thao tác thật.',
'Câu vừa rồi về {topic} chỉ là mình nghĩ thành lời, đừng làm gì vội.',
'Thôi để nguyên {topic} như cũ, mình chưa yêu cầu thay đổi hay tra cứu.',
'Mình muốn dừng chuyện {topic} ở đây, chưa cần thêm thao tác.',
'Với {topic}, hôm nay mình chỉ nói vậy thôi, chưa có việc cho bạn làm.',
'Mình chưa đồng ý thực hiện gì ở {topic}, cứ để yên giúp mình.',
'Phần {topic} để mình suy xét tiếp, hiện không gọi công cụ nào nhé.',
'Mình đang cân nhắc {topic}, còn mọi thao tác thì tạm chưa làm.',
'Chuyện {topic} còn bỏ ngỏ, lúc này cứ giữ nguyên trạng thái.',
'Mình mới ghi nhớ chuyện {topic}, không cần tra thêm hay thay đổi gì.',
]
for p in sorted(Path('work/c-synth/banks').glob('*.yaml')):
 b=json.loads(p.read_text());app=p.stem
 if app in VARIANTS:
  tool,slot,phrases=VARIANTS[app]
  bank=list(dict.fromkeys(phrases+['Ờ, '+s[0].lower()+s[1:] for s in phrases]))
  assert len(bank)==20
  variants=b.setdefault('ask_variants',[])
  if not any(v['tool']==tool and v['slot']==slot for v in variants):variants.append({'tool':tool,'slot':slot,'phrases':bank})
 b['families']['empty']=list(dict.fromkeys(b['families']['empty']+EMPTY+['À, '+s[0].lower()+s[1:] for s in EMPTY]))
 b['c06_provenance']='Nine independently authored required-slot omissions (20 phrasings each), catalog semantics only; 40 no-action frames; no corpus sentences read.'
 p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')
print('9 missing-slot variants, 180 phrasings, 40 new empty frames per app')

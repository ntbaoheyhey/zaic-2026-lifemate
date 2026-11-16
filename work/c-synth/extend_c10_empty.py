import json
from pathlib import Path
PHRASES = [
'Mình đã thu xếp chuyện {topic} rồi, giờ không cần bạn làm thêm gì cả.',
'Người nhà lo phần {topic} giúp mình rồi, bên này cứ giữ nguyên nhé.',
'Việc {topic} đã có bạn mình phụ trách, bạn khỏi tìm hay làm thay.',
'Mình chỉ muốn kể là đang bận chuyện {topic}, chưa nhờ bạn xử lý đâu.',
'Tối nay mình bận mất rồi, phần {topic} không cần thực hiện gì nhé.',
'Kế hoạch {topic} còn chưa thành hình, hiện mình không cần tra thông tin.',
'Chuyện {topic} mình mới nghe nhắc thôi, đừng làm thành yêu cầu nha.',
'Chưa bàn xong với mọi người về {topic}, bạn đừng bắt đầu thao tác.',
'Mình sẽ tự mở ứng dụng {topic} khi rảnh, lúc này khỏi giúp gì nhé.',
'Hiện mình đang nghe điện thoại, giữ nguyên mọi thứ liên quan {topic} nha.',
'Nghe có vẻ hay nhưng chuyện {topic} để lúc khác; đừng làm gì bây giờ.',
'Tui nhắc tới {topic} để nhớ thôi, hổng có nhờ tra cứu hay thay đổi chi.',
'Phần {topic} để tui hỏi lại người nhà đã, bạn không cần xử lý.',
'Mình chưa sẵn sàng bắt đầu việc {topic}, không cần chuẩn bị thao tác nào.',
'Cảm ơn, về {topic} mình đã có người giúp nên bạn cứ để yên.',
'Mình kể kế hoạch {topic} cho bạn nghe vậy thôi; chưa yêu cầu thực hiện.',
'Chuyện {topic} mới là dự tính xa thôi, đừng xử lý lúc này nghen.',
'Mình chỉ đang nghĩ ra phương án cho {topic}, hiện chưa cần trợ giúp.',
'Bữa nay nhiều việc quá, tạm bỏ qua phần {topic}; giữ mọi thứ đang có.',
'Đề nghị về {topic} mình còn phải suy xét, bạn chưa cần tìm gì hết.',
'Mình chưa hỏi ý kiến gia đình về {topic}, hiện cứ để nguyên đã.',
'Khoản {topic} có người lo riêng rồi, đừng tự tra hay thực hiện giúp mình.',
'Tôi sẽ tự quyết chuyện {topic}; lúc này bạn cứ chờ, không làm gì thêm.',
'Chưa tới lúc giải quyết {topic} đâu, tôi chỉ nói sơ kế hoạch vậy thôi.',
'Tui đang trao đổi với bạn về {topic}, không cần bạn thao tác thay nghen.',
'Mình mới nghĩ tới {topic} hồi nãy, chưa muốn ứng dụng thực hiện điều gì.',
'Tạm chưa có nhu cầu {topic}, bạn để mọi thứ bình thường giúp mình.',
'Chưa thống nhất được chuyện {topic}, mình không yêu cầu xử lý bước nào.',
'Mình còn đang nói dở ý về {topic}, đừng vội hiểu thành lệnh thực hiện.',
'Đối với {topic}, hôm nay mình chỉ trao đổi thôi, không thao tác nhé.',
]
for p in Path('work/c-synth/banks').glob('*.yaml'):
 b=json.loads(p.read_text());b['families']['empty']=list(dict.fromkeys(b['families']['empty']+PHRASES));p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')
p=Path('work/c-synth/banks/parking.yaml');b=json.loads(p.read_text())
b['selection_phrases'] += [
'Giúp mình so các bãi ở {place}: loại “{excluded}” trước, chỉ xét bãi chưa đầy; bãi tính tiền một giờ ít nhất thì giữ chỗ từ {when}, đủ {q} giờ. Không còn bãi nào thì thôi.',
'Mình cần gửi xe {q} giờ bắt đầu {when} ở khu {place}. Tìm rồi so phí theo giờ, tránh “{excluded}”, đặt bãi rẻ nhất còn chỗ; không có thì đừng đặt.',
'Ở {place} mình muốn đặt chỗ từ {when} trong {q} giờ. Hãy tìm bãi, bỏ “{excluded}” ra, chọn bãi còn chỗ giá một giờ thấp nhất; hết bãi hợp thì dừng.',
'Tra giúp chỗ gửi xe khu {place} với. Mình loại “{excluded}”, chọn bãi khác còn chỗ tính theo giờ rẻ nhất để đặt {q} giờ, bắt đầu {when}; không tìm thấy thì thôi.'
]
p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')

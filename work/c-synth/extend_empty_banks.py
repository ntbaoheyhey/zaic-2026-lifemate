"""C-authored alternatives for explicit no-action turns; no corpus inputs."""
import json
from pathlib import Path
PHRASES = [
'Tôi chỉ đang nghĩ về {topic}, chưa muốn nhờ ứng dụng làm gì.',
'Để tôi tự xử lý chuyện {topic}, bạn không cần thao tác.',
'Mình nói chuyện {topic} cho vui thôi, bây giờ khỏi làm gì nhé.',
'Chưa quyết định chuyện {topic} đâu, cứ chờ tôi nói rõ rồi hẵng làm.',
'Khoan đụng tới ứng dụng {topic}, tôi muốn để mọi thứ như cũ.',
'Về {topic} thì tôi đang phân vân, chưa nhờ bạn xử lý bước nào hết.',
'Tạm gác việc {topic} lại nhé, không cần tra cứu hay cập nhật gì.',
'Nãy giờ chỉ là ý tưởng về {topic}, mình chưa yêu cầu thực hiện.',
'Bữa nay mình chưa cần trợ giúp {topic}, cứ để nguyên vậy nghen.',
'Chuyện {topic} chưa có yêu cầu gì cụ thể, bạn đợi mình một chút.',
'Tôi đang nói về {topic} thôi, đừng hiểu là tôi muốn làm ngay nhé.',
'Giờ mình muốn nghỉ một lát, chuyện {topic} để đó, khỏi thao tác.',
'Hổng có việc gì cần bạn làm trong {topic} lúc này đâu.',
'Thôi, việc {topic} để mình tính lại, đừng tra hay đổi dữ liệu gì.',
'Mình chưa nhờ làm chi về {topic} cả, cứ giữ y nguyên giúp mình.',
'Không cần mở thông tin {topic}, mình chỉ nhắc đến vậy thôi.',
'Chuyện {topic} tính sau cũng được, hiện giờ chưa bắt đầu gì nha.',
'Ờ, mình chưa muốn dùng chức năng {topic}, đừng thực hiện bước nào.',
'Bạn cứ chờ nhé, tôi còn đang cân nhắc {topic} và chưa chốt việc gì.',
'Về {topic} thì hiện tại mình không có yêu cầu hành động.',
'Đang bàn tới {topic} thôi mà, chưa cần kiểm tra hay xử lý đâu.',
'Tôi muốn tự suy nghĩ thêm về {topic}, bạn khoan làm gì hết.',
'Không có yêu cầu mới về {topic}, giữ mọi thứ đang có như vậy.',
'Chưa cần giúp mình {topic} đâu, khi nào cần mình sẽ nói rõ.',
'Mình vừa nhắc tới {topic} nhưng chưa có ý định thao tác ngay.',
'Tạm thời để yên phần {topic} nhé, đừng tìm kiếm gì cho mình.',
'Cũng chưa vội chuyện {topic}, lúc này bạn không phải làm gì cả.',
'Tôi vẫn đang cân nhắc {topic}, chưa cho phép thay đổi hay tra cứu.',
'Chuyện {topic} không cần giải quyết bây giờ, cứ để đó cho tôi.',
'Chưa có chi cần làm về {topic} mô, bạn đợi mình nói tiếp đã.',
'Rứa thì mình để chuyện {topic} lại, giờ chưa yêu cầu gì thêm.',
'Mình đổi ý, chưa làm việc {topic} nữa, giữ nguyên trạng thái nha.',
'Đừng tra dữ liệu {topic} lúc này, mình còn chưa nghĩ xong.',
'Chỉ là mình đang kể chuyện {topic}, không phải nhờ làm giúp.',
'Tôi chưa nhờ bạn thực hiện điều gì trong {topic}, cứ đợi đã.',
'Chuyện {topic} để lúc khác hẵng tính, đừng làm thêm bước nào.',
'À, chưa cần xử lý phần {topic} đâu, mình chỉ nói ý định thôi.',
'Giờ chưa động tới {topic} nhé, mình muốn quyết định sau.',
'Bên {topic} tạm thời không cần kiểm tra gì cho mình nghen.',
'Mình đang do dự về {topic}, khoan thực hiện bất cứ việc gì nhé.',
]
for p in Path('work/c-synth/banks').glob('*.yaml'):
 b=json.loads(p.read_text()); b['families']['empty']=list(dict.fromkeys(b['families']['empty']+PHRASES))
 p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')
print('Extended eleven empty banks with forty distinct C-authored phrasings.')

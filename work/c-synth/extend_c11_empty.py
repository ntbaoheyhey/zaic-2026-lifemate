import json
from pathlib import Path
phrases=[
'Mình mới nghĩ tới yêu cầu này: {request} Nhưng khoan thực hiện nha, mình chưa chốt đâu.',
'Có thể lát nữa mình sẽ nhờ thế này: {request} Giờ thì chưa nhờ, đừng làm gì nhé.',
'Tui đang cân nhắc: {request} Chưa phải yêu cầu chính thức nghen, bạn cứ giữ nguyên.',
'Mình nháp ý định ra thôi: {request} Đừng tra hay thao tác lúc này, để mình tính tiếp.',
'Ý tưởng ban đầu là thế này nè: {request} Mà mình còn phân vân, bạn chưa thực hiện nhé.',
'Đây chỉ là phương án mình đang nghĩ: {request} Mình chưa đồng ý làm đâu nha.',
'Tạm hình dung yêu cầu như vầy: {request} Khoan làm bất cứ bước nào, mình mới nháp thôi.',
'Nếu quyết định xong mình sẽ nhờ: {request} Bây giờ chưa có quyết định, đừng thực hiện.',
'Mình kể dự định để bạn hiểu thôi: {request} Hiện tại không cần bạn tra cứu hay thay đổi gì.',
'Phương án mình đang bàn là: {request} Để bàn xong đã nha, đừng xử lý ngay.',
'À, có lúc mình định nhờ như sau: {request} Nhưng giờ hoãn lại rồi, bạn để yên mọi thứ.',
'Tui chỉ nghĩ thử thôi nghen: {request} Chưa muốn làm thiệt đâu, hổng cần thao tác.',
'Mình đang soạn một yêu cầu: {request} Nó mới là bản nháp, bạn đừng thực hiện nhé.',
'Có một ý định thế này: {request} Mình nói để tham khảo thôi, hiện chưa yêu cầu làm.',
'Chuyện này mình chưa quyết: {request} Cứ chờ mình chốt rồi mới làm, giờ giữ nguyên nha.',
'Mình mới tính sơ bộ thôi: {request} Chưa chốt phương án đó, nên đừng bắt đầu giúp mình.',
'Lúc rảnh có thể mình sẽ nhờ: {request} Hiện tại khỏi chuẩn bị hay làm thay mình nhé.',
'Mình đang cân nhắc phương án này nữa: {request} Đừng hiểu thành lệnh thực hiện bây giờ nha.',
'Ban đầu mình định yêu cầu: {request} Nhưng đã đổi ý, không cần làm gì nữa nghen.',
'Nghe mình kể dự tính thôi nhé: {request} Mình chưa muốn thực hiện, giữ nguyên ứng dụng giùm.',
]
for p in Path('work/c-synth/banks').glob('*.yaml'):
 b=json.loads(p.read_text())
 b['families']['empty']=list(dict.fromkeys(b['families']['empty']+phrases))
 b['c11_empty_provenance']='C-authored deferred drafts explicitly prohibit current execution; slots come from the unused typed goal.'
 p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')
p=Path('outputs/handoff/v22/C/c13-c11-plan.json');d=json.loads(p.read_text());d['empty_retry']={'attempt':'r03','reason':'r02 exhausted fixed parking empty phrasings after 1500 checkpoints. Added twenty slot-bearing hypothetical drafts explicitly prohibiting execution, with no relaxation of near-duplicate thresholds.'};p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
print('Added twenty deferred-draft empty phrasings per app')

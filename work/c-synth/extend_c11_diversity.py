import json
from pathlib import Path
history=[
'Nghe mình nói lại lần này nhé. {request}',
'Mình đã nghĩ xong rồi, giờ làm theo câu này. {request}',
'Yêu cầu lúc nãy còn đang cân nhắc; bây giờ mình quyết thế này: {request}',
'Cái mình muốn chốt cuối cùng là thế này nha. {request}',
'Bạn theo lời mới này của mình giúp với. {request}',
'Giờ mình đã chọn xong, thực hiện giúp nhé. {request}',
'Mình đổi lại ý định một chút, lấy yêu cầu này làm chính. {request}',
'Chốt lại sau khi xem thông tin hồi nãy: {request}',
'Mình vừa tính lại, làm thế này mới đúng ý mình. {request}',
'Ừ, giờ khỏi chờ nữa nha, mình chọn rồi. {request}',
'Bạn nghe phần mình chốt lại đây. {request}',
'Sau khi cân nhắc, mình quyết định như vầy nè. {request}',
'Lúc nãy mình chưa quyết, còn bây giờ thì rõ rồi. {request}',
'Cho mình nói lại yêu cầu cuối cùng, bạn làm theo nha. {request}',
'Ờ, mình đã suy nghĩ kỹ, thực hiện như sau giùm. {request}',
'Mình chốt phương án này sau cùng nhé. {request}',
'À, đợi mình nói hết ý mới rồi làm nha. {request}',
'Chuyện vừa trao đổi ấy, mình quyết thế này nghen. {request}',
'Giờ mình sửa lại yêu cầu rồi đó, nghe câu này nhé. {request}',
'Rứa mình thống nhất làm như vầy. {request}',
]
topup=[
'Số dư thẻ đi xe cần tăng thêm {amount} đồng, bạn nạp giùm nha.',
'Bạn giúp mình nạp một khoản {amount} đồng vào thẻ dùng đi tàu điện nhé.',
'Lần này mình muốn bổ sung đúng {amount} đồng cho thẻ giao thông.',
'Thẻ đi lại của mình, nạp thêm vào đó {amount} đồng nghen.',
'Mình chuẩn bị đi xe buýt, nạp giúp {amount} đồng cho thẻ với.',
'Cộng thêm cho thẻ xe công cộng một khoản {amount} đồng bằng cách nạp tiền nha.',
'Tiền nạp vào thẻ giao thông lần này là {amount} đồng, làm giùm mình.',
'Đưa thêm {amount} đồng vào số dư thẻ tàu điện giúp mình nha.',
'Tui cần nạp tiền thẻ xe buýt, khoản nạp là {amount} đồng nghen.',
'Nạp thẻ dùng đi xe công cộng một lần với số tiền {amount} đồng nhé.',
'Nhờ bạn thực hiện nạp thêm {amount} đồng cho thẻ đi lại của mình.',
'Khoản mình muốn nạp vào thẻ giao thông là {amount} đồng đó.',
'À, bổ sung số dư thẻ xe buýt bằng một khoản nạp {amount} đồng giùm.',
'Cho mình giao dịch nạp thẻ tàu điện, số tiền nạp {amount} đồng nha.',
'Mình muốn thẻ đi xe có thêm {amount} đồng nữa, bạn nạp hộ mình.',
'Bạn nạp tiền cho thẻ giao thông của mình đi, lấy mức {amount} đồng nhé.',
'Thực hiện một lượt nạp {amount} đồng vào thẻ xe buýt giùm tui nghen.',
'Phần thẻ phương tiện công cộng, mình cần nạp vào {amount} đồng.',
'Nạp giúp mình khoản {amount} đồng cho thẻ đi lại, đúng số ấy nha.',
'Ờ, thẻ tàu điện của mình cần bổ sung {amount} đồng, nạp giúp với.',
]
for p in Path('work/c-synth/banks').glob('*.yaml'):
 b=json.loads(p.read_text())
 b['families']['history_correction']=list(dict.fromkeys(b['families']['history_correction']+history))
 if p.stem=='public_transit':
  b['tools']['public_transit.topup_card']=list(dict.fromkeys(b['tools']['public_transit.topup_card']+topup))
 b['c11_diversity_provenance']='C-authored corrections and transit top-up wording; no corpus or public inputs.'
 p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')
print('20 new correction phrasings per app and 20 new top-up phrasings')

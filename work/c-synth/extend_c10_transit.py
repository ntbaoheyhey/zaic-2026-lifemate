import json
from pathlib import Path
p=Path('work/c-synth/banks/public_transit.yaml')
b=json.loads(p.read_text())
b.setdefault('missing_slots',{})['amount']=[
'Nạp tiền vào thẻ đi xe buýt giúp mình; số tiền cụ thể mình chưa nói.',
'Mình muốn tăng số dư thẻ giao thông, nhưng còn thiếu khoản cần nạp.',
'Cho mình nạp thêm tiền đi tàu điện, bao nhiêu thì bạn hỏi lại mình nhé.',
'Nạp thẻ xe buýt dùm mình với, mình quên đọc số tiền mất rồi.',
'Ờ, làm giúp phần nạp tiền thẻ giao thông, mình chưa đưa con số.',
'À, mình cần nạp tiền cho thẻ đi lại, còn nạp bao nhiêu mình chưa chốt.',
'Bổ sung tiền vào thẻ giao thông nha, mà mình chưa xác định số tiền.',
'Nạp thêm vào thẻ tàu điện giùm, để mình trả lời số tiền sau câu hỏi của bạn.',
'Mình nhờ bạn nạp thẻ đi xe, nhưng số tiền còn chưa rõ.',
'Thẻ xe buýt cần nạp thêm tiền, mình chưa nói mức nạp đâu nghen.',
'Hỗ trợ mình nạp tiền vào thẻ giao thông với, còn thiếu số tiền đó.',
'Mình muốn thực hiện nạp thẻ đi tàu, nhưng chưa cung cấp khoản nạp.',
'Nhờ nạp tiền thẻ phương tiện công cộng, con số cụ thể thì mình chưa chọn.',
'Nạp thẻ đi lại cho mình nha, nhớ hỏi mình cần nạp bao nhiêu.',
'Mình đang cần thêm tiền vào thẻ xe buýt, chưa nói số tiền nên bạn hỏi lại nhé.',
'Làm giúp mình giao dịch nạp tiền thẻ giao thông, số tiền còn bỏ trống.',
'Nạp vào thẻ tàu điện giúp với; mình mới nói việc nạp, chưa nói nạp bao nhiêu.',
'Mình nhờ nạp thẻ xe buýt, mà quên mất chưa đưa ra số tiền.',
'Nạp tiền cho thẻ giao thông dùm tui, khoản cần nạp tui hổng nói rõ rồi.',
'Cho tui nạp thêm thẻ đi xe nghen, số tiền bao nhiêu thì hỏi tui lại.',
'Nhờ bạn bổ sung số dư thẻ xe buýt; mình chưa quyết định bổ sung mấy đồng.',
'Mình muốn nạp thẻ tàu điện. Phần tiền cần nạp mình chưa khai đó.',
'Nạp thẻ giao thông hộ mình, còn mỗi thông tin số tiền chưa có.',
'Làm phần nạp tiền đi xe công cộng giúp mình, mình chưa nêu mức tiền.',
'Tui muốn thêm tiền vào thẻ đi xe, mà chưa nói rõ thêm bao nhiêu.',
'Nhờ nạp giúp thẻ xe buýt nha; bạn cần hỏi lại tui số tiền đó.',
'Mình cần nạp tiền thẻ giao thông bây giờ, nhưng chưa cho bạn biết khoản nạp.',
'Nạp thẻ đi tàu cho mình với; thiếu số tiền thì hỏi mình ngay nha.',
'Ờ, yêu cầu của mình là nạp thẻ giao thông, số tiền mình còn chưa nói.',
'Thêm tiền cho thẻ đi lại giúp mình. Mình chưa chọn mức nạp cụ thể.',
'Nạp tiền vào thẻ xe buýt giùm; mình mới nói loại giao dịch, chưa nói số tiền.',
'À, nhờ nạp thẻ phương tiện công cộng, phần cần bổ sung là bao nhiêu mình chưa cung cấp.'
]
p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')

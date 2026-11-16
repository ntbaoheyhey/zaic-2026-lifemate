"""New transit top-up requests with invented journey context and an absent amount."""
import json
from pathlib import Path
p=Path('work/c-synth/c50-banks/public_transit.yaml');bank=json.loads(p.read_text())
forms=[
 'Mình sắp đi từ {origin} tới {destination}, nạp thêm cho thẻ giao thông với; mức tiền thì hỏi mình trước nha.',
 'Nạp tiền thẻ xe buýt để mình đi {origin} qua {destination}; mình chưa bảo nạp bao nhiêu đâu.',
 'Chuyến đi của tui là {origin} tới {destination}, nhờ nạp thẻ nhưng tui chưa chốt khoản tiền nghen.',
 'Mình dùng thẻ đi từ {origin} sang {destination}, cần nạp thêm mà chưa quyết định con số.',
 'Chuẩn bị đi {origin} đến {destination} rồi, giúp nạp tiền thẻ giao thông; để mình trả lời mức nạp sau.',
 'Tui muốn thêm tiền vào thẻ dùng cho đường {origin} tới {destination}, còn số tiền thì chưa nói rõ nha.',
 'Thẻ để đi {origin} qua {destination} ấy, nạp tiền vào giúp mình nhưng hỏi lại khoản cần nạp đã.',
 'Sắp đi xe công cộng từ {origin} đến {destination}, mình cần nạp thẻ và vẫn chưa đưa số tiền.',
 'Nạp hộ thẻ đi lại cho hành trình {origin} sang {destination}; mức nạp còn đang bỏ trống đó.',
 'Mình đi {origin} tới {destination} bằng thẻ giao thông, muốn nạp thêm mà quên nói bao nhiêu.',
 'À, thẻ đi xe để tới {destination} từ {origin} cần nạp thêm, số tiền mình chưa xác nhận nha.',
 'Giúp nạp tiền vào thẻ buýt cho chuyến {origin} sang {destination}, nhưng mình chưa chọn khoản nạp.',
 'Vụ thẻ đi lại cho đường {origin} tới {destination}, tui muốn nạp tiền; hỏi tui con số cụ thể nghen.',
 'Nạp thêm vào thẻ tàu xe để đi từ {origin} tới {destination}, phần bao nhiêu tiền mình chưa chốt.',
 'Tôi chuẩn bị đi {origin} đến {destination}, nhờ nạp tiền thẻ giao thông, còn mức tiền tôi chưa nêu.',
 'Ờ, thêm tiền vào thẻ dùng đi {origin} qua {destination} giúp mình, bạn còn phải hỏi mình nạp bao nhiêu.',
 'Nhờ nạp thẻ giao thông cho hành trình từ {origin} sang {destination}; tôi chưa nói số tiền muốn thêm.',
 'Mình dùng thẻ buýt đi {origin} tới {destination}; nạp thêm giúp với, nhưng chưa có thông tin mức nạp.',
 'Thẻ đi xe từ {origin} sang {destination} cần thêm tiền, mình muốn nạp mà chưa chỉ rõ khoản nào.',
 'Nạp tiền thẻ để tui đi {origin} đến {destination} nha; số tiền bao nhiêu tui hổng chốt được, hỏi lại giùm.'
]
assert len(set(forms))==20
bank['missing_slots']['amount'].extend(forms)
bank['c50_provenance']='C-authored missing-amount phrasings with U2 invented journey context; no copied examples.'
p.write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
# Correct a colloquial phrase before any new delivery; existing source checkpoint is retained.
p=Path('work/c-synth/c50-banks/recipes.yaml');bank=json.loads(p.read_text())
bank['recipe_detail_guard']['unknown'][3]='Tra cách làm {name} nghen, hổng cần {equipment} mới lưu, đã lưu sẵn thì thôi.'
p.write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
print('20 new top-up forms; no amount inferred from route context')

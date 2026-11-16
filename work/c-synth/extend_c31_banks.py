"""C-authored missing alert-symbol contrasts; no corpus input."""
import json
from pathlib import Path
src=Path('work/c-synth/c30-banks');out=Path('work/c-synth/c31-banks');out.mkdir(exist_ok=False)
requests=[
 'Cài cảnh báo cổ phiếu khi giá {direction} {price} đồng nha, mã nào thì mình chưa nói.',
 'Ờ, báo cho tôi lúc giá cổ phiếu {direction} mốc {price} đồng, còn thiếu mã cần theo dõi.',
 'Mình muốn báo giá cổ phiếu {direction} {price} đồng, chưa chọn mã cụ thể nhé.',
 'Nhờ đặt cảnh báo chứng khoán theo chiều {direction} ngưỡng {price} đồng, mình chưa cung cấp mã.',
 'À, cài giùm báo lúc giá cổ phiếu {direction} {price} đồng, mã theo dõi còn bỏ trống.',
 'Cho cảnh báo cổ phiếu nếu giá {direction} {price} đồng; tôi chưa nêu mã nha.',
 'Báo giá giúp khi cổ phiếu {direction} {price} đồng, để mình chọn mã sau.',
 'Tôi muốn một cảnh báo khi giá cổ phiếu {direction} mốc {price} đồng, mã thì chưa chốt.',
 'Dùm tôi đặt báo cổ phiếu theo ngưỡng {price} đồng, chiều {direction}, chưa có mã cụ thể.',
 'Nhắc mình nếu giá cổ phiếu {direction} {price} đồng nghen, tôi còn thiếu mã.',
 'Mình đang cài cảnh báo cổ phiếu {direction} mức {price} đồng, còn mã nào chưa nói.',
 'Đặt giúp cảnh báo chứng khoán khi giá {direction} {price} đồng, thông tin mã chưa có nha.',
 'Ờm, giá cổ phiếu {direction} ngưỡng {price} đồng thì báo mình, mã theo dõi chưa chọn.',
 'Cho mình báo giá cổ phiếu theo chiều {direction} {price} đồng, chưa đưa mã đâu nhé.',
 'Mốc {price} đồng, chiều giá {direction}; cài báo cổ phiếu giúp, mã chưa cung cấp.',
 'Mình cần cảnh báo giá cổ phiếu {direction} {price} đồng, còn mã để mình nói tiếp.',
 'Nhờ cài báo cổ phiếu với điều kiện giá {direction} {price} đồng nha; mình chưa chỉ rõ mã.',
 'Báo cho tôi khi giá cổ phiếu {direction} {price} đồng, tôi còn đang chọn mã nghen.',
 'À, giá cổ phiếu {direction} mốc {price} đồng là nhắc, hiện chưa có mã mình muốn theo dõi.',
 'Giúp đặt báo chứng khoán chiều {direction}, mức {price} đồng nhé; mã còn thiếu.',
]
answers=[
 'Mã mình chọn là {symbol}, giữ mốc {price} đồng nha.',
 'Ờ, theo dõi {symbol} với ngưỡng {price} đồng vừa nói nhé.',
 'Cổ phiếu {symbol} nha, mức báo vẫn {price} đồng.',
 'Mình muốn mã {symbol}, giữ giá đích {price} đồng giùm.',
 'À, cài cho {symbol} theo mốc {price} đồng đó nhé.',
 'Chọn {symbol} giúp tôi, ngưỡng {price} đồng như đã nói.',
 'Với cảnh báo {price} đồng, mã cần theo dõi là {symbol}.',
 'Mã {symbol} nghen, cứ để mức {price} đồng đã chọn.',
 'Tôi điền mã {symbol}, giá cảnh báo {price} đồng giữ nguyên.',
 'Dạ, {symbol} là mã mình muốn, mốc vẫn {price} đồng.',
 'Theo dõi {symbol} cho cảnh báo ở mức {price} đồng nha bạn.',
 'Mình chốt mã {symbol}, giữ ngưỡng báo {price} đồng nhé.',
 'Cứ chọn cổ phiếu {symbol}, mức {price} đồng như mình vừa nói.',
 'Nhờ dùng mã {symbol}, ngưỡng giá {price} đồng không đổi.',
 'Ờm, cảnh báo {price} đồng ấy cài cho mã {symbol} nha.',
 'Mã để theo dõi là {symbol}; giữ mức giá {price} đồng nghen.',
 'Điền {symbol} vào mã cổ phiếu giúp tôi, ngưỡng vẫn {price} đồng.',
 'Đúng mã {symbol} nha, còn mốc giá để {price} đồng.',
 'Cho {symbol} làm mã theo dõi, giữ giá đích {price} đồng giùm mình.',
 'Mình chọn cổ phiếu {symbol} cho cảnh báo mức {price} đồng đó.',
]
assert len(requests)==len(set(requests))==len(answers)==len(set(answers))==20
for p in src.glob('*.yaml'):
 b=json.loads(p.read_text())
 if p.stem=='stocks':
  b['secondary_clarification']['slots']['symbol']={'requests':requests,'answers':answers,'question':'Bạn muốn đặt cảnh báo cho mã cổ phiếu nào?'}
 b['c31_provenance']='C-authored missing alert-symbol wording; no corpus or analysis input.'
 (out/p.name).write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')
print('40 original symbol-slot forms; all existing tool and family banks retained.')

"""Original optional-checkout wording; catalog and invented cart slots only."""
import json
from pathlib import Path

source = Path('work/c-synth/c31-r02-banks')
target = Path('work/c-synth/c32-banks')
target.mkdir(exist_ok=False)
forms = {
 'grocery': {
  'defaults': [
   'Ờ, chốt giỏ đi chợ có {q} hộp {item} giùm tôi nha.',
   'Đặt luôn giỏ {q} hộp {item} đang có nhé.',
   'Mình lấy giỏ đi chợ gồm {q} hộp {item}, đặt hàng giúp mình.',
   'À, mua hết giỏ {q} hộp {item} hiện tại nghen.',
   'Giỏ thực phẩm {q} hộp {item} đã chọn xong, chốt đơn đi bạn.',
   'Đặt mua giùm số {item} trong giỏ, đang có {q} hộp đó.',
   'Tôi muốn đặt toàn bộ giỏ đi chợ chứa {q} hộp {item}.',
   'Cho mình chốt đơn đi chợ, giỏ hiện có {q} hộp {item}.',
   'Dùm tôi đặt giỏ {q} hộp {item} này nha.',
   'Giỏ {q} hộp {item} nè, mình đồng ý mua hết rồi nhé.',
   'Mình hổng chọn thêm nữa, đặt giỏ {q} hộp {item} giùm.',
   'Đơn đi chợ này lấy hết {q} hộp {item} trong giỏ nghen.',
   'Chốt mua luôn giỏ hàng thực phẩm gồm {q} hộp {item}.',
   'Ờm, giỏ {item} có {q} hộp đã ổn, đặt hàng đi nhé.',
   'Giúp mình chuyển giỏ {q} hộp {item} thành đơn đi chợ nha.',
   'Lấy hết giỏ đi chợ đang có {q} hộp {item}, nhờ đặt dùm.',
   'Mình quyết mua giỏ {q} hộp {item}, bạn chốt giúp nhé.',
   'À, giỏ đi chợ {q} hộp {item} đó, đặt mua ngay giùm.',
   'Cho đặt đơn từ giỏ {q} hộp {item} hiện tại nha bạn.',
   'Bấy nhiêu được rồi, đặt giỏ đi chợ {q} hộp {item} cho tui.',
  ],
  'explicit': [
   'Chốt giỏ {q} hộp {item}, giao tới {address} nha.',
   'Ờ, đặt mua {q} hộp {item} trong giỏ rồi giao {address} giúp.',
   'Mình lấy hết giỏ đi chợ có {q} hộp {item}, địa chỉ là {address}.',
   'Đặt giỏ {q} hộp {item} với nơi nhận {address} nghen.',
   'À, chốt đơn thực phẩm {q} hộp {item}, chuyển tới {address} nhé.',
   'Cho tôi mua giỏ {q} hộp {item}, nhận ở {address}.',
   'Nhờ đặt toàn bộ giỏ {q} hộp {item}, giao về {address}.',
   'Giỏ đi chợ {q} hộp {item} đã đủ, chốt đơn đến {address} nha.',
   'Mua hết {q} hộp {item} đang trong giỏ, nơi giao {address} nhé.',
   'Dùm mình đặt giỏ {q} hộp {item}, gửi đến {address}.',
   'Giỏ {q} hộp {item} này giao {address}, chốt mua luôn nghen.',
   'Tôi chọn địa chỉ {address} cho đơn đi chợ {q} hộp {item}, đặt giúp.',
   'Đặt đơn từ giỏ {q} hộp {item}, mang tới {address} nha bạn.',
   'Ờm, mua giỏ {q} hộp {item} và giao theo địa chỉ {address}.',
   'Chốt mua {q} hộp {item} trong giỏ cho mình, nơi nhận là {address}.',
   'Đơn {q} hộp {item} trong giỏ ấy, đặt và giao tới {address} dùm.',
   'Tui lấy giỏ đi chợ {q} hộp {item}, giao về {address} nghen.',
   'Nhờ chốt giỏ {q} hộp {item}, địa chỉ nhận hàng {address}.',
   'À, giỏ hiện có {q} hộp {item}, đặt giao tới {address} giúp tôi.',
   'Mình xác nhận mua hết giỏ {q} hộp {item} và nhận ở {address}.',
  ],
 },
 'ecommerce': {
  'defaults': [
   'Giỏ mua sắm có {q} cái {item}, chốt đơn giùm mình nha.',
   'Ờ, đặt hết giỏ {q} cái {item} đang có nhé.',
   'Mình quyết mua {q} cái {item} trong giỏ, đặt hàng giúp.',
   'Cho chốt giỏ đồ online {q} cái {item} này nghen.',
   'À, giỏ {q} cái {item} đã chọn xong, mua luôn giùm.',
   'Đặt đơn từ giỏ mua sắm hiện có {q} cái {item} nha bạn.',
   'Mình lấy hết giỏ {q} cái {item}, chốt mua nhé.',
   'Nhờ đặt mua toàn bộ giỏ chứa {q} cái {item}.',
   'Giỏ online {q} cái {item} đó, đặt hàng cho tui nghen.',
   'Dùm mình chốt đơn {q} cái {item} đang trong giỏ.',
   'Giỏ {item} đang có {q} cái, cho mình mua hết nha.',
   'Mình hổng thêm món nữa, chốt giỏ {q} cái {item} giùm.',
   'Đặt luôn giỏ hàng online gồm {q} cái {item} nhé.',
   'Ờm, mua cả giỏ {q} cái {item}, mình chọn xong rồi.',
   'Tôi xác nhận đặt giỏ {q} cái {item}, làm giúp nhé.',
   'Cho giỏ {q} cái {item} này thành đơn hàng nha.',
   'Mua số {item} trong giỏ hiện tại, đủ {q} cái đó bạn.',
   'À, giỏ mua sắm {q} cái {item} này được rồi, chốt đơn đi.',
   'Nhờ bạn đặt hết {q} cái {item} có sẵn trong giỏ.',
   'Chốt giỏ online chứa {q} cái {item} cho mình với nha.',
  ],
  'explicit': [
   'Chốt giỏ {q} cái {item}, giao {address}, {payment} nha.',
   'Ờ, đặt {q} cái {item} trong giỏ tới {address}, mình {payment}.',
   'Mua hết giỏ {q} cái {item}, nhận ở {address} và {payment} nhé.',
   'Cho chốt đơn {q} cái {item}, địa chỉ {address}, chọn {payment}.',
   'À, giỏ {q} cái {item} đặt về {address}, {payment} giùm.',
   'Đặt giỏ online {q} cái {item}, nơi nhận {address}, {payment} nghen.',
   'Tôi lấy giỏ {q} cái {item}, giao tới {address} và {payment}.',
   'Nhờ mua giỏ {q} cái {item}, gửi {address}, mình {payment} nha.',
   'Giỏ {q} cái {item} chốt luôn, dùng {payment}, giao {address}.',
   'Mình muốn {payment} cho giỏ {q} cái {item}, đặt tới {address} nhé.',
   'Dùm tôi đặt toàn bộ giỏ {q} cái {item}, nhận {address}, {payment}.',
   'Giỏ mua sắm {q} cái {item} giao {address}, chốt đơn với {payment}.',
   'Chốt mua {q} cái {item} đang trong giỏ, {payment}, nhận tại {address}.',
   'Tui đặt giỏ {q} cái {item} về {address}, {payment} nghen.',
   'Đơn từ giỏ {q} cái {item} ấy, mua và giao {address}, {payment} nha.',
   'Ờm, mua giỏ {q} cái {item}, địa chỉ nhận {address}, mình {payment}.',
   'Cho đặt giỏ {q} cái {item}, chọn {payment} và giao tới {address}.',
   'Giúp mình chốt giỏ {q} cái {item} đến {address}, cách trả là {payment}.',
   'Mình xác nhận giỏ {q} cái {item}, giao {address}, dùng {payment} nhé.',
   'À, đặt hết giỏ {q} cái {item} cho tôi, {payment}, nơi nhận {address}.',
  ],
 },
}
for p in source.glob('*.yaml'):
 bank=json.loads(p.read_text())
 if p.stem in forms:
  config=forms[p.stem]
  for mode in ('defaults','explicit'):
   assert len(config[mode])==len(set(config[mode]))==20
  config['logic_words']=['chốt','mua','đặt','giỏ','hết','toàn bộ','thành đơn','xác nhận','cái','hộp','giao','nhận','địa chỉ','thanh toán']
  bank['optional_checkout']=config
 bank['c32_provenance']='C-authored optional-checkout forms; schema/runtime and invented cart slots only.'
 (target/p.name).write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
print('Authored80 checkout forms; retained all11 app banks and prior family banks.')

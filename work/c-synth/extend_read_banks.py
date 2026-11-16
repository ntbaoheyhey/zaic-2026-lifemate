"""Additional C-authored, no-slot lookup wording; no example corpus read."""
import json,hashlib
from pathlib import Path
# Retain exact bank bytes used for already generated batches before extending.
for folder in ('c01','c02-r02','c03'):
 out=Path('work/c-synth')/folder;g=json.loads((out/'generation.json').read_text());(out/'banks').mkdir(exist_ok=True)
 for name,pin in g['banks_sha256'].items():
  b=json.loads((Path('work/c-synth/banks')/name).read_text())
  if folder=='c01':b['families']['empty']=b['families']['empty'][:20]
  payload=(json.dumps(b,ensure_ascii=False,indent=2)+'\n').encode()
  assert hashlib.sha256(payload).hexdigest()==pin,(folder,name)
  (out/'banks'/name).write_bytes(payload)
PHRASES={
'stocks.get_portfolio':[
'Coi dùm tài khoản đang nắm những mã cổ phiếu nào.',
'Tôi muốn kiểm tra toàn bộ phần cổ phiếu mình đang sở hữu.',
'Danh mục chứng khoán hiện tại có những gì vậy, mở cho mình xem.',
'Liệt kê tên mã và số lượng cổ phiếu trong tài khoản cho tôi.',
'Mình quên đang giữ cổ phiếu nào rồi, bạn tra lại giùm.',
'Cho coi phần nắm giữ chứng khoán của mình một chút nha.',
'Hiện trong danh mục của tôi có bao nhiêu cổ phiếu mỗi mã?',
'Tra danh mục đầu tư cổ phiếu giúp mình, chưa đặt lệnh gì nhé.',
'Mình chỉ cần xem số cổ phiếu đang giữ, không giao dịch lúc này.',
'Có những mã nào trong phần sở hữu của tôi, coi giúp với.',
'Mở phần thông tin các khoản nắm giữ cổ phiếu cho mình nhé.',
'Tôi muốn rà lại danh sách mã cổ phiếu trong danh mục.',
],
'ecommerce.order_status':[
'Các đơn mua hàng của mình hiện tới đâu rồi, xem giúp nhé.',
'Tôi cần tra tiến độ tất cả đơn đã đặt bên mua sắm.',
'Cho mình kiểm tra danh sách đơn hàng và tình trạng từng đơn.',
'Mấy món đặt mua online đang ra sao, bạn mở thông tin cho tôi.',
'Rà lại các đơn thương mại điện tử của mình giùm với.',
'Tôi muốn biết hiện mỗi đơn mua hàng đang ở trạng thái nào.',
'Xem hộ tôi phần đơn đã đặt trong ứng dụng mua sắm nhé.',
'Mình chưa nhớ các đơn đặt mua đang thế nào, tra lại giúp.',
'Cho coi thông tin đơn hàng mua sắm đang lưu trong tài khoản.',
'Tôi chỉ muốn xem các đơn mua hàng, chưa hủy hay trả gì cả.',
'Liệt kê tình trạng đơn mua online cho mình kiểm tra một lượt.',
'Bên mua sắm có những đơn nào của tôi vậy, mở ra xem giúp.',
],
'parking.list_sessions':[
'Tôi đang có những phiên giữ chỗ đậu xe nào vậy?',
'Cho coi toàn bộ các lượt gửi xe đã ghi trong tài khoản.',
'Rà lại thông tin các phiên đỗ xe của mình giúp nhé.',
'Tôi muốn kiểm tra những lần đặt chỗ giữ xe đang có.',
'Mở phần các lượt gửi xe để tôi xem thông tin nhé.',
'Có những phiên đậu xe nào của mình trong ứng dụng vậy?',
'Tra lại những lượt đặt bãi đỗ xe cho mình một chút.',
'Tôi chỉ muốn xem các phiên gửi xe, chưa kết thúc phiên nào.',
'Đưa mình xem danh sách lần gửi xe đã lưu trong tài khoản.',
'Mình cần biết các phiên đỗ xe hiện đang ghi nhận ra sao.',
'Thử kiểm tra phần đặt chỗ gửi xe của tôi có những lượt nào.',
'Cho tôi rà danh sách phiên đỗ trong ứng dụng giữ xe nha.',
],
 'train_bus_tickets.my_bookings':[
'Tôi đã đặt những vé tàu hay xe khách nào rồi vậy?',
'Cho mình xem tất cả lượt đặt vé đi lại đang có.',
'Rà lại thông tin vé tàu và vé xe đã đặt giùm tôi.',
'Mở phần vé tàu xe của tôi để kiểm tra một chút.',
'Có những lượt đặt chỗ tàu xe nào trong tài khoản của mình?',
'Mình muốn nhìn lại danh sách vé tàu và xe khách đã giữ.',
'Tra phần vé đi lại đã mua giúp mình, chưa thay đổi gì nhé.',
'Bạn coi dùm mình hiện có những mã đặt vé tàu xe nào.',
'Liệt kê các booking tàu xe mà tôi đã đặt nhé.',
'Tôi cần xem thông tin các lượt đặt vé tàu xe của mình.',
'Mở lại danh sách đặt chỗ tàu hoặc xe khách cho tôi coi.',
'Kiểm tra những vé tàu và xe đã ghi nhận trong tài khoản.',
],
}
for tool,phrases in PHRASES.items():
 p=Path('work/c-synth/banks')/(tool.split('.')[0]+'.yaml');b=json.loads(p.read_text());b['tools'][tool]=list(dict.fromkeys(b['tools'][tool]+phrases));p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')
print('Pinned original bank snapshots; added 48 independent lookup phrasings.')

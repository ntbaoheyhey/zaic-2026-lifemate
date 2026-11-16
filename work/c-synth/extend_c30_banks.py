"""Original C30 clarification wording, composed from typed tool slots only."""
import json
from pathlib import Path

source = Path('work/c-synth/c29-banks')
target = Path('work/c-synth/c30-banks')
target.mkdir(exist_ok=False)
price_requests = [
 'Ờ, đặt báo giá mã {symbol} khi giá {direction} mức tôi chọn nha.',
 'Mình cần cảnh báo {symbol} lúc giá {direction} một ngưỡng, để mình chọn mức.',
 'Nhắc giùm khi {symbol} {direction} mốc giá mình muốn nhé.',
 'À, cài cảnh báo cho {symbol} theo chiều {direction}, còn mức giá mình chưa nói.',
 'Báo tôi nếu giá {symbol} {direction} ngưỡng đã chọn, tôi chưa đưa con số nha.',
 'Cho mình đặt báo khi {symbol} {direction} mốc mong muốn, chưa chốt giá cụ thể.',
 'Nhờ đặt thông báo giá {symbol} {direction} mức của tôi nghen.',
 'Giá mã {symbol} mà {direction} ngưỡng thì nhắc mình, mình còn thiếu con số.',
 'Cài giùm cảnh báo {symbol} theo hướng {direction}, mức bao nhiêu tôi sẽ nói.',
 'Tôi muốn được báo khi {symbol} {direction} giá đích, đang chọn ngưỡng nè.',
 'Ờm, báo cho tôi khi giá {symbol} {direction} mốc cần theo dõi nhé.',
 'Mình muốn theo dõi {symbol}, giá {direction} ngưỡng thì báo, ngưỡng chưa chốt.',
 'Dùm mình cài báo {symbol} lúc giá {direction} một mức, tôi chưa nêu mức ấy.',
 'Nhờ bạn báo khi {symbol} {direction} ngưỡng của tôi; con số còn thiếu nha.',
 'Đặt cảnh báo mã {symbol} theo chiều {direction} giúp, giá ngưỡng tôi chưa cung cấp.',
 'Mình hổng muốn bỏ lỡ lúc {symbol} {direction} mốc giá đích, cài báo giúp nha.',
 'Giúp tôi theo dõi {symbol} và báo lúc giá {direction} ngưỡng tôi định chọn.',
 'À, báo giá {symbol} khi {direction} mức tôi muốn, để tôi nói con số sau.',
 'Cho thông báo {symbol} nếu giá {direction} mốc đã định, tôi còn chưa ghi mức.',
 'Cảnh báo cho mình mã {symbol} theo hướng {direction} nghen, đang thiếu giá đích.',
]
price_answers = [
 'Mốc {price} đồng cho {symbol} nhé.',
 'Ờ, ngưỡng của mã {symbol} là {price} đồng nha.',
 'Mình chọn giá {price} đồng cho cảnh báo {symbol}.',
 'Cài mức {price} đồng với mã {symbol} giùm tôi.',
 'À, con số mình muốn ở {symbol} là {price} đồng.',
 'Với {symbol}, lấy ngưỡng {price} đồng nghen.',
 'Mã {symbol} thì đặt mốc {price} đồng dùm mình.',
 'Tôi chốt {price} đồng làm mức báo cho {symbol}.',
 'Giá ngưỡng {symbol} là {price} đồng, làm giúp nhé.',
 'Cho {symbol} dùng mốc {price} đồng nha bạn.',
 'Mình nói giá cụ thể nè: {symbol}, {price} đồng.',
 'Đúng mức {price} đồng cho mã {symbol} giúp tôi.',
 'Dạ, chọn {price} đồng làm ngưỡng của {symbol}.',
 'Ngưỡng theo dõi {symbol} mình muốn là {price} đồng.',
 'Lấy {price} đồng cho {symbol}, cài cảnh báo nhé.',
 'Ờm, báo mã {symbol} theo mốc {price} đồng nha.',
 'Mình quyết mức {price} đồng với {symbol} rồi.',
 'Chốt giá báo cho {symbol} ở {price} đồng nghen.',
 'Bạn điền {price} đồng vào ngưỡng mã {symbol} giùm.',
 'Giá mình chọn cho {symbol}: {price} đồng, nhé.',
]
direction_requests = [
 'Đặt cảnh báo mã {symbol} ở ngưỡng {price} đồng giùm, mình chưa chọn chiều.',
 'Ờ, theo dõi {symbol} với mốc {price} đồng, còn báo trên hay dưới chưa nói.',
 'Mình muốn báo giá {symbol} quanh mốc {price} đồng, chiều báo chưa chốt nha.',
 'Cài giùm thông báo {symbol} mức {price} đồng; mình chưa chọn trên hoặc dưới.',
 'À, đặt báo {symbol} tại ngưỡng {price} đồng, hướng biến động tôi chưa nêu.',
 'Nhờ theo dõi {symbol} ở mốc {price} đồng, chiều cảnh báo đang bỏ trống.',
 'Cho cảnh báo {symbol} mức {price} đồng nha, tôi còn thiếu hướng báo.',
 'Tôi muốn cài báo giá mã {symbol}, ngưỡng {price} đồng, chưa rõ phía nào.',
 'Đặt báo giúp mã {symbol} với {price} đồng làm mốc, chiều sẽ nói sau.',
 'Mình chọn mốc {price} đồng cho {symbol}; cài báo giùm, chưa chọn hướng.',
 'Nhờ bạn cài cảnh báo {symbol} ngưỡng {price} đồng, còn chiều chưa chốt.',
 'Ờm, báo giá {symbol} theo mốc {price} đồng nghen, hướng báo mình chưa nói.',
 'Dùm tôi đặt ngưỡng {price} đồng cho {symbol}, chiều cảnh báo còn thiếu.',
 'Giá đích là {price} đồng cho {symbol}, tôi muốn báo nhưng chưa chọn chiều.',
 'Thông báo mã {symbol} dùng mốc {price} đồng nha; chưa chọn báo phía nào.',
 'Cài báo cho {symbol} với ngưỡng {price} đồng, tôi chưa nêu trên hay dưới.',
 'Mình cần cảnh báo {symbol} mức {price} đồng, còn hướng thì chưa cung cấp.',
 'Cho mình đặt báo {symbol} theo giá {price} đồng; phía báo còn đang cân nhắc.',
 'Mốc {price} đồng, mã {symbol}; nhờ cài cảnh báo, hướng chưa điền nha.',
 'Giúp cài báo giá {symbol} ngưỡng {price} đồng nghen, chiều chưa xác định.',
]
direction_answers = [
 'Báo lúc {symbol} {direction} {price} đồng nha.',
 'Ờ, chọn chiều {direction} ngưỡng {price} đồng cho {symbol}.',
 'Với {symbol}, khi giá {direction} {price} đồng thì nhắc mình.',
 'Mình muốn {symbol} {direction} mốc {price} đồng mới báo nhé.',
 'À, cứ báo khi {symbol} {direction} giá {price} đồng giùm.',
 'Hướng mình chọn là {direction} mức {price} đồng ở mã {symbol}.',
 'Cho {symbol} báo theo chiều {direction} {price} đồng nghen.',
 'Dạ, mã {symbol} giá {direction} {price} đồng thì báo tôi.',
 'Cài cho {symbol} theo hướng {direction} mốc {price} đồng nha.',
 'Tôi chốt khi {symbol} {direction} ngưỡng {price} đồng sẽ được nhắc.',
 'Nhờ báo {symbol} lúc giá {direction} {price} đồng giúp mình.',
 'Chiều cảnh báo là {direction} {price} đồng, áp dụng cho {symbol}.',
 'Giá {symbol} {direction} mốc {price} đồng thì thông báo nhé.',
 'Mình chọn báo khi {symbol} {direction} ngưỡng {price} đồng nè.',
 'Ờm, với mã {symbol} thì báo lúc {direction} {price} đồng.',
 'Dùm mình cài chiều {direction} mức {price} đồng cho {symbol}.',
 'Chỉ báo {symbol} khi giá {direction} {price} đồng nha bạn.',
 'Thông báo giúp tôi lúc {symbol} {direction} mốc {price} đồng.',
 'Chốt hướng {direction} ngưỡng {price} đồng cho mã {symbol} nghen.',
 'Cứ để giá {symbol} {direction} {price} đồng là báo cho mình nhé.',
]
reason_requests = [
 'Mình muốn trả đơn có {item} đã nhận, nhờ làm yêu cầu trả hàng nhé.',
 'Ờ, gửi yêu cầu trả lại {item} trong đơn đã giao giúp mình.',
 'Cho tôi trả hàng {item} đã nhận trong đơn vừa tra nha.',
 'À, mình muốn làm thủ tục trả đơn {item} đã giao, giúp với.',
 'Với đơn đã nhận chứa {item}, làm hồ sơ để mình gửi trả nhé.',
 'Nhờ bạn làm yêu cầu trả {item} trong đơn đã giao nghen.',
 'Mình cần trả lại món {item} thuộc đơn đã nhận, làm giúp nhé.',
 'Đơn có {item} đã giao ấy, mình muốn gửi yêu cầu trả hàng.',
 'Dùm tôi yêu cầu trả lại {item} trong đơn đã nhận nha.',
 'Cho mình làm yêu cầu hoàn trả món {item} ở đơn vừa giao.',
 'Tôi muốn trả {item} của đơn đã nhận, bạn tạo yêu cầu giúp.',
 'Ờm, đơn {item} đã giao trong danh sách, xin trả hàng nhé.',
 'Gửi giùm yêu cầu trả món {item} thuộc đơn đã giao cho tôi.',
 'Nhờ làm thủ tục trả {item} của đơn tôi đã nhận nha bạn.',
 'Mình cần gửi trả món {item} đã nhận, bạn hỗ trợ thủ tục nha.',
 'Đơn đã giao có {item}, cho tôi yêu cầu trả món đó nghen.',
 'Tạo dùm mình yêu cầu trả hàng {item} trong đơn đã nhận.',
 'À, xin trả {item} của đơn đã giao mà bạn vừa tra giúp.',
 'Mình muốn trả lại hàng {item} ở đơn đã nhận, nhờ xử lý.',
 'Giúp tôi gửi yêu cầu trả {item} của đơn đã giao nhé.',
]
reason_answers = [
 'Lý do trả {item} là {reason} nha.',
 'Ờ, trả món {item} vì {reason}, làm giúp nhé.',
 'Mình chọn lý do {reason} cho việc trả {item}.',
 'À, với {item} thì lý do là {reason}.',
 'Ghi giúp {reason} làm lý do trả {item} nhé.',
 'Cho đơn {item}, chọn lý do {reason} nghen.',
 'Mình yêu cầu trả {item} do {reason} nha.',
 'Tôi trả món {item} vì {reason}, đúng vậy nhé.',
 'Dạ, lý do của đơn {item}: {reason}.',
 'Nhờ ghi {reason} cho yêu cầu trả {item}.',
 'Về {item}, mình trả vì {reason} nha bạn.',
 'Lấy lý do {reason} để trả {item} giùm mình.',
 'Đơn có {item} ấy, lý do trả là {reason}.',
 'Mình chốt lý do {reason} với món {item}.',
 'Dùm tôi ghi trả {item} vì {reason} nhé.',
 'Ờm, {reason}, đó là lý do mình trả {item}.',
 'Xin chọn {reason} cho lượt trả hàng {item}.',
 'Mình muốn trả {item}, cụ thể vì {reason}.',
 'Bạn điền lý do {reason} cho đơn {item} giúp.',
 'Lý do {reason}, áp dụng cho món {item} vừa nói nha.',
]
configs = {
 'stocks': {'tool':'stocks.set_price_alert','logic_words':['cảnh báo','ngưỡng','mốc','hướng','chiều'], 'slots': {
   'price':{'requests':price_requests,'answers':price_answers,'question':'Bạn muốn đặt cảnh báo ở ngưỡng giá bao nhiêu?'},
   'direction':{'requests':direction_requests,'answers':direction_answers,'question':'Bạn muốn được báo khi giá cao hơn hay thấp hơn ngưỡng đó?'},
 }},
 'ecommerce': {'tool':'ecommerce.request_return','logic_words':['trả','lý do','đã giao','đã nhận'], 'history_requests':['Xem giúp tôi danh sách đơn hàng và trạng thái giao hàng nhé.'], 'history_reply':'Đây là các đơn hàng và trạng thái hiện tại của bạn.', 'slots': {
   'reason':{'requests':reason_requests,'answers':reason_answers,'question':'Bạn muốn trả đơn hàng này vì lý do gì?'},
 }},
}
for p in source.glob('*.yaml'):
 bank=json.loads(p.read_text())
 if p.stem in configs:
  for config in configs[p.stem]['slots'].values():
   for name in ('requests','answers'):
    assert len(config[name])==len(set(config[name]))==20
  bank['secondary_clarification']=configs[p.stem]
 bank['c30_provenance']='C-authored required-slot contrast wording; tool spec and invented fixtures only.'
 (target/p.name).write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
print('Authored 120 forms for three required-slot contrasts; eleven existing app banks retained.')

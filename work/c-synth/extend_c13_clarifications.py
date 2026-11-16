"""Independently authored clarification dialogue banks; no corpus input."""
import json
from pathlib import Path

cores = {
'grocery': [
'Cho mình thêm món vừa tìm thấy vào giỏ đi chợ',
'Mình muốn mua món vừa hiện trong kết quả tìm kiếm',
'Đưa mặt hàng vừa tra vào giỏ hàng thực phẩm giúp mình',
'Món trong kết quả đó mình lấy nhé, còn số hộp để mình nói tiếp',
'Mình chọn sản phẩm vừa tìm, thêm vào giỏ giúp mình'],
'ecommerce': [
'Thêm sản phẩm vừa tìm được vào giỏ mua sắm trực tuyến',
'Mình muốn lấy món hàng vừa hiện trong kết quả',
'Cho mặt hàng đã tra đó vào giỏ hàng của mình',
'Mình chọn sản phẩm trong kết quả vừa rồi, số cái mình sẽ chốt',
'Giúp mình mua món vừa tìm bên cửa hàng trực tuyến'],
'pantry': [
'Mình đã dùng món đứng đầu danh sách tủ bếp, cập nhật lại giúp',
'Ghi đã tiêu thụ nguyên liệu đầu tiên vừa hiện trong tủ',
'Trừ phần mình đã dùng của món đầu danh sách trong tủ bếp',
'Món đầu tiên trong danh sách mình đã sử dụng rồi, số gói mình nói sau',
'Cập nhật lượng đã dùng cho nguyên liệu ở dòng đầu vừa xem'],
'parking': [
'Đặt giúp mình chỗ ở bãi vừa tìm từ {when}',
'Giữ chỗ đậu xe tại bãi vừa tra, bắt đầu {when}',
'Mình chọn bãi trong kết quả đó, đặt từ {when} nhé, thời lượng mình chưa nói',
'Cho mình đặt chỗ ở bãi vừa hiện, vào {when}',
'Mình muốn gửi xe ở bãi vừa tìm bắt đầu {when}'],
'train_bus_tickets': [
'Đặt giúp mình vé cho chuyến vừa tìm được',
'Mình chọn chuyến vừa tra, mua vé giúp mình',
'Cho mình lấy ghế trên chuyến trong kết quả đó',
'Đặt chỗ chuyến vừa hiện nha, còn số ghế mình chưa nói',
'Mình muốn đi chuyến vừa tìm, giữ ghế giúp mình'],
'event_tickets': [
'Đặt vé sự kiện vừa hiện trong kết quả cho mình',
'Mình muốn mua vé cho sự kiện vừa tra',
'Cho mình lấy vé chương trình vừa tìm thấy',
'Đặt giúp vé sự kiện đó, số vé mình sẽ nói ngay',
'Mình chọn chương trình trong kết quả vừa rồi, mua vé giúp'],
'stocks': [
'Đặt lệnh {side} mã {symbol} theo giá thị trường giúp mình',
'Mình muốn {side} cổ phiếu {symbol} theo giá thị trường',
'Cho mình lệnh {side} cổ phiếu {symbol}, dùng giá thị trường',
'Mình chọn {side} mã {symbol} theo giá thị trường, số cổ phiếu mình nói sau',
'Thực hiện lệnh thị trường {side} cổ phiếu {symbol} giúp mình'],
'public_transit': [
'Nạp tiền vào thẻ đi xe buýt cho mình',
'Cho mình nạp thêm vào thẻ giao thông',
'Mình muốn tăng số dư thẻ xe buýt',
'Nạp thẻ giao thông giúp, khoản tiền mình sẽ nói tiếp',
'Thêm tiền cho thẻ đi lại công cộng của mình'],
'habit_tracker': [
'Đánh dấu việc đầu tiên trong danh sách thói quen đã xong, ngày nào mình chưa nói',
'Mình đã hoàn thành thói quen đầu danh sách, chờ mình chốt ngày ghi',
'Ghi hoàn thành thói quen đứng đầu vừa xem, ngày ghi mình nói sau',
'Việc đầu trong danh sách mình đã làm rồi, còn ngày mình sẽ nói rõ',
'Đánh dấu xong thói quen đầu tiên vừa hiện, để mình nhớ lại ngày'],
'translator': [
'Dịch câu “{text}” cho mình, ngôn ngữ đích mình chưa nói',
'Chuyển câu “{text}” sang một ngôn ngữ khác, chờ mình chọn tiếng',
'Giúp mình dịch “{text}”, tiếng nào thì mình nói tiếp',
'Mình muốn dịch câu “{text}”, còn ngôn ngữ cần dịch sang mình chưa chốt',
'Câu cần dịch là “{text}”, để mình chọn ngôn ngữ đích'],
}
settings={
'grocery':('grocery.add_to_cart','quantity','hộp','Bạn muốn thêm mấy hộp?'),
'ecommerce':('ecommerce.add_to_cart','quantity','cái','Bạn muốn lấy mấy cái?'),
'pantry':('pantry.consume','quantity','gói','Bạn đã dùng mấy gói?'),
'parking':('parking.reserve','hours','giờ','Bạn cần đặt trong mấy giờ?'),
'train_bus_tickets':('train_bus_tickets.book','seats','ghế','Bạn cần đặt mấy ghế?'),
'event_tickets':('event_tickets.book','quantity','vé','Bạn muốn mua mấy vé?'),
'stocks':('stocks.place_order','quantity','cổ phiếu','Số lượng cổ phiếu bạn muốn đặt là bao nhiêu?'),
'public_transit':('public_transit.topup_card','amount','đồng','Bạn muốn nạp bao nhiêu tiền?'),
'habit_tracker':('habit_tracker.log','date','','Bạn muốn ghi hoàn thành cho ngày nào?'),
'translator':('translator.translate','to_lang','','Bạn muốn dịch sang tiếng nào?'),
}
quantity_answers=[
'{value} {unit} nha.',
'Ờ, {value} {unit} nhé.',
'Mình chốt {value} {unit}, làm giúp nha.',
'Cho mình {value} {unit} thôi.',
'À, lấy {value} {unit} giùm mình.',
'Tui chọn {value} {unit} nghen.',
'{value} {unit}, đúng vậy nha.',
'Số mình chốt là {value} {unit}.',
'Ừ, cứ {value} {unit} mà làm.',
'Mình tính rồi, {value} {unit} là được.',
'Bạn làm theo {value} {unit} giúp nhé.',
'Chốt lại là {value} {unit} nha bạn.',
'Ờ để mình nói rõ: {value} {unit}.',
'Mình cần {value} {unit}, cứ làm đi.',
'Nhớ là {value} {unit} thôi nhé.',
'{value} {unit} là số mình muốn.',
'Giờ mình chốt {value} {unit} nghen.',
'À, con số cuối cùng là {value} {unit}.',
'Mình trả lời nè, {value} {unit} nha.',
'Đúng rồi, làm {value} {unit} giùm mình.',
]
date_answers=[
'{value} nhé.',
'Mình ghi cho {value} nha.',
'À, là {value} đó.',
'Ờ, chọn {value} giùm mình.',
'Ghi nhận vào {value} nha bạn.',
'Mình nhớ ra rồi, {value}.',
'Chốt ngày là {value}, ghi giúp nhé.',
'{value} mới đúng nha.',
'Bạn lấy {value} giùm mình.',
'Tui muốn ghi cho {value} nghen.',
'Để mình nói rõ: {value}.',
'Mình làm vào {value}, ghi lại giúp.',
'Ờ đúng rồi, {value} đó.',
'Ngày cần ghi là {value}.',
'Cứ theo {value} mà ghi nha.',
'Cho vào ngày {value} nhé.',
'Mình chọn mốc {value}.',
'Là {value}, ghi hoàn thành giùm.',
'Giờ nhớ rồi, chọn {value} nha.',
'Ngày mình chốt là {value}.',
]
language_answers=[
'{value} nha.',
'Dịch sang {value} giúp mình.',
'À, mình chọn {value}.',
'Chuyển qua {value} nhé.',
'Tui cần {value} nghen.',
'Ngôn ngữ đích là {value}.',
'Ờ, lấy bản {value} giùm.',
'Cho mình bản dịch {value}.',
'Sang {value} nha bạn.',
'Mình chốt {value}, dịch giúp nhé.',
'Cứ dịch qua {value} giùm mình.',
'Là {value} đó.',
'Tiếng mình muốn là {value}.',
'Ừ, dùng {value} nhé.',
'Mình muốn câu đó bằng {value}.',
'Bạn dịch ra {value} cho mình.',
'Chốt lại, {value} nha.',
'À, bản {value} nhé.',
'Mình chọn bản dịch sang {value}.',
'{value}, đúng rồi đó.',
]
for app, core in cores.items():
    tool,slot,unit,question=settings[app]
    requests=[]
    for phrase in core:
        lower=phrase[0].lower()+phrase[1:]
        requests.extend([phrase+'.','Ờ, '+lower+' nhé.', 'Nhờ bạn chút: '+lower+'.',phrase+', giùm mình với.'])
    answers=date_answers if slot=='date' else language_answers if slot=='to_lang' else quantity_answers
    path=Path('work/c-synth/banks')/(app+'.yaml')
    bank=json.loads(path.read_text())
    bank['clarification']={'tool':tool,'slot':slot,'unit':unit,'question':question,'requests':requests,'answers':answers}
    bank['c13_provenance']='C-authored pending requests and short slot answers, only invented goals and catalog slots.'
    path.write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
print('Added 20 pending requests and 20 short replies per supported app; ten apps.')

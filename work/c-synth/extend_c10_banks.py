"""Author choice/exclusion wording without reading any corpus."""
import json
from pathlib import Path
PHRASES={
'grocery':[
'Tra {query} bên đi chợ nha, bỏ qua “{excluded}”, rồi thêm {q} hộp của loại rẻ nhất còn bán vào giỏ; không có loại hợp thì thôi.',
'Ờ, tìm {query} giúp mình, trừ “{excluded}” ra; chọn một loại còn hàng giá thấp nhất và cho {q} hộp vào giỏ đi chợ, hết lựa chọn thì đừng thêm.',
'Kiếm {query} trong ứng dụng đi chợ, loại “{excluded}” mình không lấy; có loại khác còn bán thì lấy {q} hộp của loại rẻ nhất vào giỏ.',
'Mở tìm kiếm {query} giùm, hổng lấy “{excluded}” đâu; trong các loại còn hàng khác, thêm {q} hộp của loại giá thấp nhất vào giỏ.',
'Tìm cho mình {query}, chừa “{excluded}” ra nghen; chọn đúng một loại rẻ nhất còn hàng để thêm {q} hộp vào giỏ đi chợ, không có thì thôi.',
'Bạn coi có {query} nào nhé. Bỏ “{excluded}” khỏi lựa chọn, lấy {q} hộp của loại còn bán rẻ nhất cho vào giỏ; không có thì dừng.',
'Mình cần tra {query} để đi chợ, đừng chọn “{excluded}”; có loại khác còn hàng thì thêm {q} hộp của loại rẻ nhất vào giỏ.',
'Tra các loại {query} nha; loại “{excluded}” bị loại trừ. Trong phần còn bán, chọn giá thấp nhất rồi thêm {q} hộp vào giỏ, không còn loại nào thì thôi.',
'À, kiếm {query}, ngoại trừ “{excluded}”, rồi lấy {q} hộp của một loại còn hàng rẻ nhất bỏ vào giỏ đi chợ; không có thì đừng làm tiếp.',
'Xem {query} bên đi chợ giúp với. Mình không mua “{excluded}”, chỉ thêm {q} hộp của loại rẻ nhất còn bán trong các loại khác, không có thì thôi.',
'Tra {query} dùm mình, chọn một loại giá thấp nhất còn hàng, nhưng tuyệt đối bỏ qua “{excluded}”; thêm {q} hộp vào giỏ nếu tìm được.',
'Tìm {query} trước, “{excluded}” thì chừa ra. Loại khác nào rẻ nhất và còn hàng thì bỏ {q} hộp vô giỏ đi chợ nha, không có thì thôi.',
'Cho mình xem các loại {query}, trừ “{excluded}” ra khỏi lựa chọn; thêm {q} hộp loại còn bán rẻ nhất vào giỏ, chẳng còn loại nào thì dừng.',
'Kiểm tra {query} nhé, đừng lấy “{excluded}”. Mình muốn {q} hộp của một loại khác có giá thấp nhất còn bán trong giỏ đi chợ; không có thì thôi.',
'Coi {query} có những loại mô, bỏ qua “{excluded}”; lựa một loại rẻ nhất còn hàng rồi thêm {q} hộp vào giỏ, hổng có thì khỏi thêm.',
'Tra {query} để thêm giỏ đi chợ giùm. Loại “{excluded}” không được chọn; trong số còn bán khác, lấy {q} hộp của loại rẻ nhất, không có thì thôi.',
'Tìm {query}, rồi xét các loại còn bán ngoài “{excluded}”. Nếu còn lựa chọn thì thêm {q} hộp của loại giá thấp nhất vào giỏ đi chợ.',
'Ờ, mình muốn tìm {query} và thêm {q} hộp loại rẻ nhất còn hàng vào giỏ, trừ “{excluded}” ra nha; không có loại phù hợp thì bỏ qua.',
'Kiếm các loại {query} dùm, mình loại “{excluded}”. Chọn một loại rẻ nhất trong phần còn hàng rồi cho {q} hộp vào giỏ, không có thì thôi.',
'Tìm {query} trong đi chợ nhé; không chọn “{excluded}”, chỉ chọn loại còn bán rẻ nhất trong những loại khác để thêm {q} hộp vào giỏ, hết thì dừng.'
],
'ecommerce':[
'Tìm {query} bên mua sắm, trừ “{excluded}” ra; thêm {q} cái của mẫu rẻ nhất còn hàng vào giỏ thôi, không có mẫu hợp thì dừng.',
'Ờ, tra {query} giùm mình, hổng lấy “{excluded}”; chọn một mẫu giá thấp nhất còn bán rồi thêm {q} cái vào giỏ mua sắm, không có thì thôi.',
'Kiếm {query} trên ứng dụng mua sắm nha, bỏ qua “{excluded}”, lấy {q} cái của mẫu khác còn hàng rẻ nhất cho vào giỏ nếu có.',
'Xem các mẫu {query} giúp mình, chừa “{excluded}” ra; trong số còn bán, chọn mẫu rẻ nhất để bỏ {q} cái vào giỏ, không tìm được thì thôi.',
'Tra {query} nhé. Mình không chọn “{excluded}”; có mẫu khác còn hàng thì thêm {q} cái của mẫu giá thấp nhất vào giỏ mua sắm.',
'Tìm {query} trước, rồi loại “{excluded}”. Mẫu rẻ nhất còn bán trong số còn lại thì thêm {q} cái vào giỏ, không còn mẫu nào thì dừng.',
'Mở tìm kiếm {query} dùm, đừng chọn “{excluded}”, chỉ cho giỏ mua sắm {q} cái của mẫu khác rẻ nhất còn hàng, không có thì thôi.',
'À, kiếm {query}, ngoại trừ “{excluded}” nghen; có mẫu hợp thì lấy {q} cái mẫu rẻ nhất còn bán bỏ giỏ mua sắm.',
'Kiểm tra các mẫu {query}. Bỏ qua “{excluded}”, rồi chọn giá thấp nhất trong phần còn bán để thêm {q} cái vào giỏ, không có thì thôi.',
'Mình cần tìm {query}; “{excluded}” thì không lấy. Chọn một mẫu khác còn hàng rẻ nhất, thêm {q} cái vào giỏ thôi, không có thì dừng.',
'Coi {query} có mẫu mô còn hàng, nhưng loại “{excluded}” ra; thêm {q} cái của mẫu rẻ nhất trong số còn lại vào giỏ, không có thì thôi.',
'Tra {query} bên mua sắm giúp với; không tính “{excluded}”, chọn mẫu còn bán giá thấp nhất rồi thêm {q} cái vào giỏ nếu tìm được.',
'Tìm {query} nha, mình bỏ “{excluded}”. Những mẫu khác còn hàng thì chọn rẻ nhất và cho {q} cái vào giỏ mua sắm, hết thì thôi.',
'Xem {query} trong mua sắm, trừ mẫu “{excluded}”; lấy {q} cái mẫu rẻ nhất còn bán cho vào giỏ, không có thì khỏi thêm.',
'Tìm các mẫu {query}, rồi xét mẫu còn hàng ngoài “{excluded}”. Có mẫu nào thì thêm {q} cái của mẫu giá thấp nhất vào giỏ.',
'Ờ, tra {query}, chọn một mẫu còn hàng có giá thấp nhất nhưng không phải “{excluded}”; bỏ {q} cái vào giỏ mua sắm, không có mẫu hợp thì thôi.',
'Kiếm {query} dùm mình, mẫu “{excluded}” mình chừa ra. Mẫu còn bán nào rẻ nhất thì lấy {q} cái thêm giỏ, không có thì dừng.',
'Cho mình xem {query}, đừng lấy “{excluded}”; trong số còn hàng còn lại, thêm {q} cái của mẫu rẻ nhất vào giỏ mua sắm, hết lựa chọn thì thôi.',
'Tra {query} rồi so giá giúp mình. Loại trừ “{excluded}”, chọn một mẫu rẻ nhất còn bán để thêm {q} cái vào giỏ, không có thì thôi.',
'Tìm {query} trong mua sắm nha; bỏ qua “{excluded}” và mẫu hết hàng, rồi thêm {q} cái mẫu rẻ nhất vào giỏ, hết mẫu phù hợp thì dừng.'
],
'parking':[
'Tìm bãi xe quanh {place}, trừ “{excluded}”; chọn bãi còn chỗ có phí mỗi giờ rẻ nhất, đặt từ {when} trong {q} giờ; không có bãi hợp thì thôi.',
'Ờ, tra chỗ đậu xe khu {place}, bỏ qua “{excluded}” nha. Bãi khác còn chỗ có giá một giờ thấp nhất thì giữ {q} giờ từ {when}, không có thì dừng.',
'Kiếm bãi quanh {place}, mình hổng gửi ở “{excluded}”; có bãi khác còn chỗ thì đặt {q} giờ từ {when} ở bãi phí một giờ rẻ nhất.',
'Xem bãi đỗ gần {place} giùm, chừa “{excluded}” ra; lựa bãi còn chỗ rẻ nhất theo giờ để đặt từ {when} trong {q} giờ, không có thì thôi.',
'Tra các bãi tại {place}. Đừng chọn “{excluded}”; bãi còn chỗ có phí giờ thấp nhất trong phần còn lại thì đặt {q} giờ bắt đầu {when}, hết thì thôi.',
'Tìm bãi xe ở {place} trước nha; loại “{excluded}” ra, rồi đặt bãi còn chỗ có giá mỗi giờ rẻ nhất từ {when} trong {q} giờ, không tìm được thì thôi.',
'Mở tìm bãi quanh {place}, ngoại trừ “{excluded}”. Nếu còn bãi có chỗ, chọn phí một giờ thấp nhất và giữ {q} giờ từ {when}.',
'Kiểm tra bãi đậu xe khu {place}, mình không chọn “{excluded}”; đặt bãi khác rẻ nhất theo giờ mà còn chỗ, từ {when} trong {q} giờ, không có thì dừng.',
'À, kiếm bãi ở {place} giúp, bỏ qua “{excluded}”; giữ {q} giờ từ {when} tại bãi còn chỗ có phí giờ thấp nhất, không có bãi hợp thì thôi.',
'Coi quanh {place} có bãi mô, trừ “{excluded}”; bãi nào còn chỗ và rẻ nhất mỗi giờ thì đặt {q} giờ từ {when}, hổng có thì thôi.',
'Tra bãi đỗ khu {place} rồi so phí giờ, đừng lấy “{excluded}”; đặt bãi còn chỗ rẻ nhất trong số khác từ {when} đủ {q} giờ, không có thì dừng.',
'Tìm bãi quanh {place} nghen, bỏ “{excluded}” khỏi lựa chọn; bãi còn chỗ giá một giờ thấp nhất thì đặt {q} giờ bắt đầu {when}, hết bãi hợp thì thôi.',
'Xem bãi xe gần {place}, chọn bãi rẻ nhất theo giờ còn chỗ nhưng không phải “{excluded}”; giữ {q} giờ từ {when}, không có thì thôi.',
'Tìm giúp bãi tại {place}; “{excluded}” mình không gửi. Có bãi khác còn chỗ thì đặt bãi giá giờ thấp nhất từ {when} trong {q} giờ.',
'Tra chỗ đậu xe ở {place}, loại trừ “{excluded}”; đặt {q} giờ từ {when} ở bãi còn chỗ phí một giờ rẻ nhất, chẳng có thì dừng.',
'Kiếm bãi quanh {place} trước, chừa “{excluded}”; trong những bãi còn chỗ khác, đặt bãi phí giờ thấp nhất từ {when} trong {q} giờ, không có thì thôi.',
'Tìm bãi xe {place} dùm mình, không xét “{excluded}”; bãi còn chỗ nào có phí mỗi giờ thấp nhất thì đặt {q} giờ từ {when}, không có thì thôi.',
'Ờ, coi bãi quanh {place}, bỏ qua bãi “{excluded}”. Nếu còn bãi có chỗ thì chọn giá giờ rẻ nhất để đặt từ {when} trong {q} giờ.',
'Tra bãi khu {place} giúp với; loại “{excluded}” và bãi hết chỗ, rồi chọn phí giờ rẻ nhất, giữ {q} giờ từ {when}; hết bãi hợp thì thôi.',
'Tìm các bãi đậu xe ở {place}, ngoại trừ “{excluded}”; giữ bãi còn chỗ rẻ nhất tính theo giờ từ {when} trong {q} giờ, không có thì đừng đặt.'
],
'train_bus_tickets':[
'Tìm {vehicle} từ {origin} đến {destination} đi {day}, trừ hãng “{excluded}”; đặt {q} ghế chuyến rẻ nhất còn đủ chỗ trong phần còn lại, không có thì thôi.',
'Ờ, tra {vehicle} {origin} qua {destination} vào {day}, bỏ qua “{excluded}” nha; chuyến khác còn đủ {q} chỗ có giá ghế thấp nhất thì đặt giúp, không có thì dừng.',
'Kiếm {vehicle} đi {day} từ {origin} tới {destination}, mình hổng chọn hãng “{excluded}”; lấy {q} ghế chuyến rẻ nhất còn đủ chỗ của hãng khác nếu có.',
'Xem {vehicle} từ {origin} sang {destination} vào {day}, chừa hãng “{excluded}” ra; đặt {q} ghế chuyến giá một ghế rẻ nhất còn đủ chỗ, không có thì thôi.',
'Tra chuyến {vehicle} {origin} đến {destination} vào {day}, đừng lấy hãng “{excluded}”; đặt {q} ghế trên chuyến khác rẻ nhất còn đủ ghế, không tìm được thì thôi.',
'Tìm {vehicle} từ {origin} tới {destination} đi {day} trước nha; loại hãng “{excluded}”, rồi đặt {q} ghế chuyến còn đủ chỗ có giá ghế thấp nhất, hết thì thôi.',
'Mở tìm {vehicle} đi {day}, từ {origin} đến {destination}, ngoại trừ hãng “{excluded}”; có chuyến còn đủ {q} ghế thì đặt chuyến rẻ nhất mỗi ghế.',
'Kiểm tra {vehicle} {origin} qua {destination} vào {day}; mình không đi hãng “{excluded}”, chọn chuyến khác còn đủ chỗ rẻ nhất để đặt {q} ghế, không có thì dừng.',
'À, kiếm {vehicle} {origin} tới {destination} vào {day}, bỏ “{excluded}” ra; đặt {q} ghế ở chuyến còn đủ chỗ và giá ghế thấp nhất, không có thì thôi.',
'Coi {vehicle} từ {origin} đến {destination} đi {day} có chuyến mô, trừ hãng “{excluded}”; còn đủ {q} ghế thì chọn chuyến rẻ nhất mỗi ghế để đặt, không có thì thôi.',
'Tra {vehicle} {origin} sang {destination} vào {day} rồi so giá ghế, đừng chọn “{excluded}”; đặt {q} ghế chuyến rẻ nhất còn đủ chỗ, không có thì dừng.',
'Tìm chuyến {vehicle} từ {origin} đến {destination} vào {day}, loại trừ hãng “{excluded}”; chuyến khác đủ chỗ rẻ nhất mỗi ghế thì đặt {q} ghế, hết thì thôi.',
'Xem {vehicle} từ {origin} tới {destination} đi {day}; chọn chuyến giá ghế thấp nhất đủ {q} chỗ nhưng không phải hãng “{excluded}”, rồi đặt {q} ghế, không có thì thôi.',
'Tìm giúp {vehicle} {origin} qua {destination} vào {day}; “{excluded}” thì mình không đi. Có chuyến khác đủ chỗ thì lấy {q} ghế chuyến rẻ nhất mỗi ghế.',
'Tra {vehicle} từ {origin} đến {destination} vào {day}, bỏ qua hãng “{excluded}”; đặt {q} ghế trên chuyến còn đủ ghế có giá thấp nhất mỗi ghế, chẳng có thì thôi.',
'Kiếm {vehicle} đi {day} từ {origin} đến {destination}, chừa “{excluded}”; trong chuyến khác còn đủ chỗ, đặt {q} ghế chuyến giá ghế rẻ nhất, không có thì dừng.',
'Tìm {vehicle} {origin} tới {destination} vào {day} dùm, không xét “{excluded}”; chuyến nào đủ {q} ghế và rẻ nhất theo giá ghế thì đặt, không có thì thôi.',
'Ờ, coi {vehicle} từ {origin} sang {destination} đi {day}, bỏ hãng “{excluded}”; nếu có chuyến khác đủ chỗ, đặt {q} ghế chuyến giá ghế thấp nhất.',
'Tra {vehicle} {origin} đến {destination} vào {day}; loại “{excluded}” và chuyến thiếu ghế, rồi đặt {q} ghế chuyến còn lại rẻ nhất mỗi ghế, hết thì thôi.',
'Tìm {vehicle} từ {origin} đến {destination} vào {day}, ngoại trừ “{excluded}”; lấy {q} ghế chuyến khác có giá ghế thấp nhất còn đủ chỗ, không có thì đừng đặt.'
],
'event_tickets':[
'Tìm {query}, trừ chương trình “{excluded}”; đặt {q} vé của chương trình rẻ nhất còn đủ vé trong phần còn lại, không có thì thôi.',
'Ờ, tra {query} giùm mình, bỏ qua “{excluded}”; chọn chương trình còn đủ {q} vé có giá mỗi vé thấp nhất rồi đặt, không có thì dừng.',
'Kiếm {query} trong ứng dụng vé, mình hổng lấy “{excluded}”; có chương trình khác còn đủ vé thì đặt {q} vé chương trình rẻ nhất mỗi vé.',
'Xem các chương trình {query}, chừa “{excluded}” ra; chọn một chương trình còn đủ vé rẻ nhất mỗi vé rồi đặt {q} vé, không có thì thôi.',
'Tra {query} nha. Đừng chọn “{excluded}”; đặt {q} vé của chương trình khác có giá vé thấp nhất còn đủ vé, hết lựa chọn thì thôi.',
'Tìm {query} trước, loại “{excluded}”; chương trình rẻ nhất theo giá vé mà còn đủ {q} vé thì đặt giúp mình, không có thì dừng.',
'Mở tìm kiếm {query}, ngoại trừ “{excluded}”; có chương trình còn đủ {q} vé thì đặt {q} vé chương trình có giá vé thấp nhất.',
'Kiểm tra {query}, mình không chọn “{excluded}”; lấy {q} vé chương trình khác rẻ nhất mỗi vé còn đủ vé, không tìm được thì thôi.',
'À, kiếm {query} giúp, bỏ “{excluded}” khỏi lựa chọn; đặt {q} vé của chương trình còn đủ vé giá thấp nhất mỗi vé, không có thì dừng.',
'Coi {query} có chương trình mô, trừ “{excluded}”; chương trình nào còn đủ {q} vé và rẻ nhất mỗi vé thì đặt, hổng có thì thôi.',
'Tra {query} rồi so giá vé nha, đừng lấy “{excluded}”; đặt {q} vé chương trình còn đủ vé rẻ nhất trong những chương trình khác, không có thì thôi.',
'Tìm các chương trình {query} nghen, loại trừ “{excluded}”; chọn giá mỗi vé thấp nhất trong số còn đủ vé rồi đặt {q} vé, hết thì dừng.',
'Xem {query}, chọn chương trình còn đủ {q} vé có giá vé thấp nhất nhưng không phải “{excluded}”; đặt {q} vé nếu có chương trình hợp.',
'Tìm giúp {query}; “{excluded}” thì mình không xem. Có chương trình khác đủ vé thì đặt {q} vé chương trình rẻ nhất theo giá vé.',
'Tra {query}, bỏ qua “{excluded}”; đặt {q} vé chương trình rẻ nhất mỗi vé mà còn đủ vé, chẳng có chương trình phù hợp thì dừng.',
'Kiếm {query} trước, chừa “{excluded}”; trong phần còn đủ vé, chọn chương trình giá vé thấp nhất để đặt {q} vé, không có thì thôi.',
'Tìm {query} dùm mình, không xét “{excluded}”; chương trình nào đủ {q} vé có giá vé rẻ nhất thì đặt {q} vé, không có thì thôi.',
'Ờ, coi các chương trình {query}, bỏ qua “{excluded}”; nếu còn chương trình đủ vé thì chọn giá mỗi vé thấp nhất và đặt {q} vé.',
'Tra {query} giúp với; loại “{excluded}” và chương trình thiếu vé, rồi đặt {q} vé chương trình còn lại rẻ nhất mỗi vé, hết thì thôi.',
'Tìm {query} trong ứng dụng vé nha; không chọn “{excluded}”, lấy {q} vé chương trình khác còn đủ vé có giá vé thấp nhất, không có thì đừng đặt.'
]}
queries={'grocery':['hạt sen','gạo nếp','đậu xanh','bột ngô','hạt kê','yến mạch'], 'ecommerce':['bình nước','sổ tay','túi vải','đèn bàn','hộp bút','bút máy'], 'parking':['bãi xe'], 'train_bus_tickets':['chuyến xe'], 'event_tickets':['Đêm nhạc','Vở kịch','Triển lãm']}
for app,phrases in PHRASES.items():
 assert len(set(phrases))==20
 p=Path('work/c-synth/banks')/(app+'.yaml'); b=json.loads(p.read_text())
 b['selection_phrases']=phrases;b['selection_queries']=queries[app]
 b['selection_names']=({'grocery':['hữu cơ','sấy khô','loại nhỏ','loại lớn','rang nhạt','nguyên hạt'], 'ecommerce':['xanh ngọc','nâu đất','đỏ nâu','vàng nhạt','tím than','xám bạc'], 'parking':['Cổng Đông','Cổng Tây','Cổng Bắc','Cổng Nam','Bờ Tre','Vườn Dừa']}).get(app,['Cánh Buồm','Suối Mát','Đồi Gió','Vạt Tre','Mây Hồng','Sen Trắng'])
 b['selection_prefix']='Bãi '
 b['selection_logic_words']=['rẻ','thấp','nhất','ngoại','loại','chọn','trừ','qua','hết','đủ','khác','còn','chừa']
 b['c10_provenance']='Twenty C-authored cheapest-eligible selection/exclusion requests. Names and state fixtures invented. No external sentence input.'
 p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')
print('Five apps;100 authored selection requests')

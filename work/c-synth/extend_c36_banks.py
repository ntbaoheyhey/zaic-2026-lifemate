import json
from pathlib import Path
source=Path('work/c-synth/c35-banks');target=Path('work/c-synth/c36-banks');target.mkdir(exist_ok=False)
config={
'all':[
'Ờ, tìm các mẫu {query} cho mình, xem mọi mức giá nha.',
'Cho tôi xem {query} trên ứng dụng mua sắm, chưa đặt giới hạn giá.',
'À, tra sản phẩm {query} giùm mình, giá nào cũng xem.',
'Tui muốn tìm {query}, cứ hiện đủ các mức giá nghen.',
'Nhờ tìm giúp {query}, lần này hổng lọc theo giá.',
'Xem danh sách {query} cho mình, không cần giới hạn giá nhé.',
'Kiếm {query} dùm tôi, gồm cả loại rẻ lẫn loại đắt.',
'Mở kết quả tìm {query} nha, cứ để mọi mức giá.',
'Bạn tra {query} cho tui, chưa cần trần giá đâu.',
'Tôi chỉ muốn xem các mẫu {query}, giá bao nhiêu cũng được.',
'Ờm, cho mình kết quả {query}, không lọc giá nhé.',
'Liệt kê sản phẩm {query}, cứ giữ tất cả mức giá cho mình.',
'Tìm {query} trong cửa hàng online, chưa giới hạn ngân sách.',
'À đúng, mình xem {query} trước, đừng loại mẫu nào vì giá.',
'Nhờ bạn tra các lựa chọn {query}, hiện hết giá cao thấp nha.',
'Dùm mình tìm {query}, xem toàn bộ mức giá hiện có.',
'Mình cần danh sách {query}, tạm chưa dùng bộ lọc giá.',
'Coi những mẫu {query} giùm, giá nào cũng cho xem nghen.',
'Bạn tìm {query} nhé, không đặt mức tối đa về giá.',
'Tra {query} giúp tôi, chưa cần chọn khoảng giá.'
],
'capped':[
'Ờ, tìm {query} giá mỗi cái không quá {ceiling} đồng cho mình nha.',
'Cho tôi xem {query}, chỉ lấy mẫu có giá tối đa {ceiling} đồng.',
'À, tra {query} giùm, giá mỗi sản phẩm từ {ceiling} đồng trở xuống.',
'Tui muốn tìm {query} với trần giá {ceiling} đồng, bằng mức đó vẫn lấy nghen.',
'Nhờ tìm {query}, lọc giá không vượt {ceiling} đồng mỗi cái.',
'Xem các mẫu {query} giá bằng hoặc thấp hơn {ceiling} đồng nhé.',
'Kiếm {query} dùm mình, mỗi cái cao nhất {ceiling} đồng thôi.',
'Mở kết quả {query}, giới hạn giá tối đa {ceiling} đồng nha.',
'Bạn tra {query} giúp, bỏ mẫu giá hơn {ceiling} đồng mỗi cái.',
'Tôi muốn xem {query} có giá không quá {ceiling} đồng một sản phẩm.',
'Ờm, lọc {query} theo mức giá mỗi cái nhiều nhất {ceiling} đồng.',
'Liệt kê {query} trong mức {ceiling} đồng trở xuống cho tôi.',
'Tìm {query} trên cửa hàng online, giá một cái không vượt {ceiling} đồng.',
'À đúng, mình xem {query} với giá tối đa {ceiling} đồng, tính cả mức bằng nhé.',
'Nhờ bạn tra {query}, giữ các mẫu rẻ hơn hoặc bằng {ceiling} đồng.',
'Dùm mình tìm {query}, giá mỗi mẫu phải bằng hoặc dưới {ceiling} đồng.',
'Mình cần danh sách {query} có đơn giá cao nhất {ceiling} đồng.',
'Coi {query} giùm, mẫu nào giá hơn {ceiling} đồng thì đừng hiện nghen.',
'Bạn tìm {query} nhé, đặt trần giá {ceiling} đồng mỗi sản phẩm.',
'Tra {query} giúp tôi, chỉ hiện giá từ {ceiling} đồng trở xuống.'
],
'spoken_amounts':{
'20000':'hai mươi nghìn','25000':'hai mươi lăm nghìn','30000':'ba mươi nghìn','35000':'ba mươi lăm nghìn','40000':'bốn mươi nghìn','45000':'bốn mươi lăm nghìn','50000':'năm mươi nghìn','60000':'sáu mươi nghìn','70000':'bảy mươi nghìn','80000':'tám mươi nghìn','90000':'chín mươi nghìn','100000':'một trăm nghìn','110000':'một trăm mười nghìn','120000':'một trăm hai mươi nghìn','130000':'một trăm ba mươi nghìn','140000':'một trăm bốn mươi nghìn','150000':'một trăm năm mươi nghìn','160000':'một trăm sáu mươi nghìn','180000':'một trăm tám mươi nghìn','200000':'hai trăm nghìn'},
'logic_words':['tìm','tra','xem','kiếm','lọc','giá','đồng','nghìn','mỗi','đơn giá','một sản phẩm','tối đa','cao nhất','nhiều nhất','không quá','không vượt','bằng','thấp hơn','trở xuống','hơn','dưới','trần','mọi','tất cả','chưa','không','giới hạn','mức']}
for p in source.glob('*.yaml'):
 bank=json.loads(p.read_text())
 if p.stem=='ecommerce':bank['product_price_filters']=config;bank['c36_provenance']='C authored forty optional inclusive-price search forms and twenty money readings; catalog and invented fixtures only.'
 text=json.dumps(bank,ensure_ascii=False,indent=2)+'\n';(target/p.name).write_text(text);(Path('work/c-synth/banks')/p.name).write_text(text)
print('Wrote11 banks,40 new forms,20 spoken amounts')

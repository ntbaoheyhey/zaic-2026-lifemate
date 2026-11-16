import json,sys
from pathlib import Path
sys.path.insert(0,'scripts');import c_synth_intake as c
plan={'time':c.now(),'batch':'c35','source':'C','status':'AUTHORING','seed':4500000,'planned_sources':1200,'input_policy':'Catalog/runtime, U2 invented fixtures and C-authored wording only; no analysis input.','evidence':'c13-departure-slot-coverage.json:526 next_departures sources, all omit optional route','proposed_change':'Single20% share becomes same-fixture all-routes versus explicit-route departure pairs; zero/one/two matching departures, unrelated stops and sorted observed results. Calls precede wording. Other shares unchanged.','steps':['Author20 forms per optional-route mode','Targeted solver/replay tests and code-bank leakage check','300-source pilot, focused reading,900-source continuation','C8 intake, random20 manual audit,100 held sources,independent trainer replay and C2A receipt'],'limits':'CPU nice10,two workers;3GB C-owned cap;60GiB Mac floor'}
c.save(c.BASE/'C/c13-c35-plan.json',plan)
source=Path('work/c-synth/c34-banks');target=Path('work/c-synth/c35-banks');target.mkdir(exist_ok=False)
config={
'all':[
'Ờ, xem các chuyến sắp tới ở {stop} cho mình, mọi tuyến nha.',
'Cho mình lịch khởi hành tại {stop}, không giới hạn tuyến nào.',
'À, ở {stop} sắp có những chuyến xe nào, tra tất cả giúp tôi.',
'Nhờ xem chuyến kế tiếp tại {stop}, tuyến nào cũng lấy nghen.',
'Tui muốn xem toàn bộ chuyến sắp chạy ở {stop}.',
'Liệt kê giờ xe rời {stop} cho mọi tuyến giùm mình.',
'Ở {stop} có các chuyến khởi hành nào, cho mình xem đủ các tuyến.',
'Xem bảng giờ xuất phát từ {stop} nha, chưa cần lọc tuyến.',
'Mình cần lịch chuyến ở {stop}, cứ giữ mọi tuyến trong kết quả.',
'Bạn tra các chuyến tới tại {stop} giúp, tuyến nào cũng được.',
'Dùm tôi coi giờ khởi hành ở {stop}, lấy toàn bộ tuyến nhé.',
'Ờm, liệt kê các lượt xe tại {stop} theo lịch, không chọn riêng tuyến.',
'Mình muốn biết giờ chuyến xe ở {stop}, xem chung tất cả tuyến.',
'Bạn xem các chuyến kế tiếp tại {stop} nha, cứ để đầy đủ.',
'Coi lịch khởi hành ở {stop} dùm, mọi tuyến đều xem.',
'À đúng, tra chuyến sắp rời {stop}, đừng giới hạn theo tuyến.',
'Tìm lịch chuyến tại {stop} giùm tôi, gồm hết các tuyến nha.',
'Cho tui biết các giờ xe chạy qua {stop}, lấy mọi tuyến nghen.',
'Nhờ bạn mở danh sách chuyến sắp khởi hành ở {stop} cho tất cả tuyến.',
'Lịch xe ở {stop} thế nào, xem các chuyến của mọi tuyến giúp mình.'
],
'filtered':[
'Ờ, xem chuyến sắp tới ở {stop}, chỉ lấy {route} thôi nha.',
'Cho mình lịch khởi hành của {route} tại {stop}.',
'À, tra các chuyến {route} ở {stop} giùm tôi, bỏ tuyến khác.',
'Nhờ xem giờ xe {route} rời {stop} nghen.',
'Tui muốn coi chuyến kế tiếp của {route} tại {stop}.',
'Liệt kê chuyến ở {stop}, lọc đúng {route} giúp mình.',
'Tại {stop}, {route} sắp có chuyến nào, tra dùm nhé.',
'Xem lịch xuất phát từ {stop} cho riêng {route} nha.',
'Mình cần các giờ chạy của {route} tại {stop}, chỉ tuyến đó.',
'Bạn coi chuyến {route} ở {stop} giúp, hổng cần tuyến khác.',
'Dùm tôi xem giờ khởi hành ở {stop} của {route}.',
'Ờm, lọc lịch tại {stop} theo {route}, cho mình các chuyến phù hợp.',
'Mình muốn biết chuyến xe {route} ở {stop}, tra hộ nhé.',
'Bạn xem các chuyến tiếp theo tại {stop}, chọn riêng {route}.',
'Coi lịch xe {route} tại {stop} dùm mình nghen.',
'À đúng rồi, mình chỉ hỏi các chuyến {route} từ {stop}.',
'Tìm giờ xuất phát tại {stop} của {route} giùm tôi nha.',
'Cho tui biết lịch {route} chạy qua {stop}, tuyến khác bỏ qua.',
'Nhờ bạn tra chuyến ở {stop} với bộ lọc {route}.',
'Lịch {route} tại {stop} thế nào, xem các chuyến đúng tuyến này giúp mình.'
],
'logic_words':['chuyến','tuyến','lịch','giờ','rời','xuất phát','khởi hành','mọi','tất cả','toàn bộ','riêng','chỉ','lọc','không giới hạn','tại','ở']}
for path in source.glob('*.yaml'):
 bank=json.loads(path.read_text())
 if path.stem=='public_transit':bank['departure_routes']=config
 content=json.dumps(bank,ensure_ascii=False,indent=2)+'\n';(target/path.name).write_text(content);(Path('work/c-synth/banks')/path.name).write_text(content)
print('C35 plan and11 bank snapshots written;40 original departure forms.')

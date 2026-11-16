import json,shutil
from pathlib import Path
source=Path('work/c-synth/c20-banks-r02'); target=Path('work/c-synth/c22-banks')
target.mkdir(exist_ok=True)
phrases=[
'{lookup}. Tính cả {quantity} {unit} nha: tổng không vượt {budget} đồng thì {action}; vượt thì dừng.',
'{lookup}. Mình chỉ chốt khi tiền cho toàn bộ {quantity} {unit} nhiều nhất {budget} đồng. Đủ điều kiện mới {action}.',
'{lookup} giùm. Ngân sách cho {quantity} {unit} là {budget} đồng, tính tổng không quá mức đó mới {action}.',
'{lookup}. Nếu cộng tiền {quantity} {unit} lại không hơn {budget} đồng thì {action}; hơn mức đó thì thôi nghen.',
'{lookup} nhé. Mình có tối đa {budget} đồng cho cả {quantity} {unit}; trong mức ấy mới {action}.',
'{lookup}. So tổng chi phí của {quantity} {unit} với {budget} đồng, bằng hoặc thấp hơn thì {action}, cao hơn thì dừng.',
'{lookup} đã nha. Tính đủ tiền {quantity} {unit}; nếu không vượt ngân sách {budget} đồng thì {action}.',
'{lookup}. Mình giới hạn tổng cộng {budget} đồng cho {quantity} {unit}, đáp ứng được mới {action}.',
'{lookup} giùm mình, rồi tính tổng cho {quantity} {unit}. Không hơn {budget} đồng thì {action}, hơn thì đừng làm.',
'{lookup}. Tiền của cả {quantity} {unit} không quá {budget} đồng mới {action} nha, bằng mức đó vẫn được.',
'{lookup} trước. Cộng đủ chi phí {quantity} {unit}; trong ngân sách {budget} đồng thì {action}, vượt thì thôi.',
'{lookup}. Cho mình kiểm tổng tiền {quantity} {unit}: tối đa {budget} đồng thì {action}; cao hơn thì bỏ qua.',
'{lookup} nhé. Cả {quantity} {unit} mà tốn từ {budget} đồng trở xuống thì {action}, còn cao hơn thì dừng.',
'{lookup}. Mức trần cho tổng {quantity} {unit} là {budget} đồng, không vượt trần mới {action}.',
'{lookup} nha. Tính tiền tất cả {quantity} {unit}; tổng bằng {budget} đồng hoặc rẻ hơn thì {action}.',
'{lookup}. Mình dành {budget} đồng cho cả {quantity} {unit}; số đó đủ trả tổng tiền thì {action}, thiếu thì thôi.',
'{lookup} giùm. Nếu {quantity} {unit} cộng lại không vượt {budget} đồng thì {action}; đừng xét riêng giá một đơn vị nha.',
'{lookup}. Tổng tiền cho đúng {quantity} {unit} nằm trong {budget} đồng thì {action}; nằm ngoài mức đó thì dừng.',
'{lookup} đã. Lấy giá nhân đủ {quantity} {unit}, kết quả không quá {budget} đồng mới {action} nghen.',
'{lookup}. Mình hổng chi hơn {budget} đồng cho toàn bộ {quantity} {unit}; bằng hoặc ít hơn thì {action}.',
]
units={'grocery':'hộp','ecommerce':'cái','parking':'giờ','train_bus_tickets':'ghế','event_tickets':'vé','stocks':'cổ phiếu'}
for p in source.glob('*.yaml'):
 d=json.loads(p.read_text())
 if p.stem in units:
  d['total_budget']={'phrases':phrases,'unit':units[p.stem],'logic_words':['tổng','cộng','toàn','bộ','ngân','sách','không','vượt','quá','nhiều','nhất','tối','đa','bằng','thấp','cao','hơn','đủ','thiếu','nhân','trần','dừng','thôi','chỉ','hổng','riêng']}
  d['c22_provenance']='Twenty C-authored inclusive total-budget conditions; typed observed price times requested quantity; no corpus sentences.'
 (target/p.name).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
print('six apps, twenty total-budget forms each')

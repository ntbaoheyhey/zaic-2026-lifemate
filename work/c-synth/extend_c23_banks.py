import json
from pathlib import Path

source = Path('work/c-synth/c22-banks-r02')
target = Path('work/c-synth/c23-banks')
target.mkdir(exist_ok=False)
phrases = [
    'Ờ, {first}, với lại {second}. Xem giá cả hai trước nha; tổng không quá {budget} đồng thì làm đủ cả hai, còn quá thì thôi hết.',
    '{first} và {second} giùm mình. Chỉ làm khi cộng tiền hai phần lại không hơn {budget} đồng, hổng đủ thì bỏ cả hai nghen.',
    'Mình muốn {first}, rồi {second}. Nhưng xem giá trước đã, tổng tiền trong {budget} đồng mới làm, vượt thì đừng làm phần nào.',
    'À, xem giá giúp rồi {first} và {second} nếu tổng tiền tối đa {budget} đồng. Quá mức đó thì thôi cả hai nha.',
    '{first}, {second} nữa nhé. Ngân sách chung là {budget} đồng, tính đủ hai phần rồi mới làm; không đủ thì dừng hết.',
    'Tính giá cả hai giúp mình: {first}; {second}. Tổng bằng {budget} đồng hoặc ít hơn mới làm đủ, cao hơn thì thôi.',
    '{first} với {second}, nhưng mình chỉ chi nhiều nhất {budget} đồng cho cả hai. Tra giá trước, vượt mức là bỏ hết nha.',
    'Xem tổng tiền rồi quyết giùm: {first} và {second}. Không hơn {budget} đồng thì làm cả hai, còn hơn thì không làm cái nào.',
    'Mình định {first}, thêm việc {second}. Xem giá đầy đủ nha, trong ngân sách {budget} đồng thì làm trọn hai phần, ngoài mức đó thì thôi.',
    '{first}, rồi {second} nghen. Nhớ tra giá trước, tổng tối đa {budget} đồng mới được; vượt thì dừng cả hai chứ đừng làm một phần.',
    'Giúp mình {first} với {second}, điều kiện là tiền hai phần cộng lại không vượt {budget} đồng. Tra giá xong mới làm, vượt thì thôi hết.',
    'Ờ, tổng tiền sau khi xem giá mà từ {budget} đồng trở xuống thì {first} và {second}; cao hơn thì đừng làm bên nào.',
    '{first}, {second} luôn nha. Coi giá rồi cộng đủ cả hai, tối đa {budget} đồng thì làm; vượt ngân sách thì bỏ toàn bộ.',
    'Mình có {budget} đồng cho hai việc: {first}; {second}. Xem giá coi đủ cho cả hai thì làm, thiếu thì giữ nguyên hết.',
    'Xem giá trước giùm, nếu cả hai phần không quá {budget} đồng thì {first} rồi {second}. Bằng ngân sách vẫn được, hơn thì thôi hết.',
    '{first}, còn {second} nữa. Chỉ khi tổng sau khi tra giá không hơn {budget} đồng mới làm cả hai, không chọn làm riêng một phần nha.',
    'Coi giá cả hai rồi tính giúp: {first} và {second}. Trọn hai phần trong {budget} đồng thì làm, vượt mức đó thì dừng hết.',
    'Này, {first} với {second} nhé, nhưng nhớ xem giá. Mức chung là {budget} đồng, đủ cho cả hai thì làm, thiếu thì bỏ cả hai.',
    'Mình hổng muốn chi quá {budget} đồng tổng cộng. Xem giá rồi mới {first} và {second}; vượt mức thì không làm phần nào nghen.',
    'Tra giá xong, tổng hai phần bằng hoặc dưới {budget} đồng thì {first}, rồi {second}; nếu cao hơn thì thôi, giữ nguyên cả hai nha.',
]
logic = 'hai phần tổng cộng đủ chung ngân sách không hổng quá vượt hơn bằng dưới thấp cao tối đa nhất trong ngoài thiếu trọn toàn bộ riêng hết dừng bỏ chỉ nếu thì trước sau giữ nguyên'.split()
for path in source.glob('*.yaml'):
    data = json.loads(path.read_text())
    if path.stem in {'grocery', 'ecommerce', 'event_tickets'}:
        data['combined_budget'] = {'phrases': phrases, 'logic_words': logic}
        data['c23_provenance'] = 'C-authored two-item shared budgets with observed prices and all-or-neither writes; no corpus sentences.'
    (target / path.name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
print('Three apps, twenty authored two-item budget forms each')

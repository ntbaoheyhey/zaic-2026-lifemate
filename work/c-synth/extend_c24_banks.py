import json
from pathlib import Path

source = Path('work/c-synth/c23-banks')
target = Path('work/c-synth/c24-banks')
target.mkdir(exist_ok=False)
phrases = [
    'Ờ, xem giá và tình trạng giúp mình. Chỉ {action} khi {availability} và tổng không quá {budget} đồng; thiếu một trong hai điều kiện thì thôi nha.',
    '{action} giùm mình nếu {availability}, đồng thời tổng tiền tối đa {budget} đồng. Kiểm tra cả hai trước, không đạt thì giữ nguyên nhé.',
    'Mình muốn {action}, nhưng phải {availability} và tính cả phần này không hơn {budget} đồng. Tra trước đã, hổng đạt đủ hai ý thì đừng làm nghen.',
    'À, tra giúp xem {availability} không và giá cả phần này bao nhiêu. Nếu đủ điều kiện, tổng bằng hoặc dưới {budget} đồng thì {action}; không thì thôi.',
    'Kiểm tra giá với tình trạng trước nha: {action} khi {availability} và cả phần này trong {budget} đồng, còn thiếu điều kiện nào thì dừng.',
    '{action}, nhưng nhớ hai chuyện nha: {availability}, với tổng tiền không vượt {budget} đồng. Tra rồi chỉ làm nếu đúng cả hai.',
    'Coi giùm trước, nếu {availability} mà tổng nhiều nhất {budget} đồng thì {action}. Một trong hai không được thì bỏ qua nghen.',
    'Mình chỉ nhờ {action} sau khi kiểm tra thấy {availability} và tổng tiền từ {budget} đồng trở xuống; ngoài ra đừng làm gì nha.',
    'Xem giá với tình trạng hiện tại nhé. Nếu {availability} và tổng không quá {budget} đồng thì {action}, còn không thì giữ nguyên.',
    'Ờ, {action} nếu cả hai đều đúng: {availability} và tổng bằng {budget} đồng hoặc ít hơn. Tra cho chắc trước, thiếu điều kiện nào cũng thôi.',
    'Tra giúp giá và khả năng đáp ứng. Mình cần {availability}, tổng cũng không hơn {budget} đồng; được cả hai thì {action}.',
    '{action} giúp mình, nhưng trước hết coi {availability} không. Nếu có mà tổng tiền không vượt {budget} đồng mới làm, không thì thôi hết nhé.',
    'Này, kiểm tra hai điều trước: {availability} với cả tổng tối đa {budget} đồng. Đúng cả hai rồi mới {action}, còn thiếu thì giữ nguyên nha.',
    'Mình hổng muốn chi quá {budget} đồng cho phần này, mà còn phải {availability} nữa. Coi cả hai rồi mới {action}; không đạt thì thôi nghen.',
    'Xem giùm, chỉ {action} nếu {availability} và tổng trong mức {budget} đồng. Giá bằng mức đó vẫn được, nhưng thiếu điều kiện còn lại thì đừng làm.',
    'À, {action} khi kiểm tra thấy {availability}, với tổng không quá {budget} đồng nha. Phải đạt đồng thời, chứ chỉ đạt một ý thì thôi.',
    'Coi giá và tình trạng trước đã rồi {action} nếu {availability} và tổng tiền không hơn {budget} đồng. Hễ một điều không đúng thì dừng nhé.',
    'Mình cần {action}, điều kiện là {availability} và cả phần đó nhiều nhất {budget} đồng. Kiểm tra trước giùm, chưa đủ hai điều thì đừng làm.',
    'Tra xong thấy {availability}, tổng cũng bằng hoặc thấp hơn {budget} đồng thì {action} nha. Không được một trong hai thì bỏ qua.',
    'Ờ, kiểm tra rồi hãy {action}: phải {availability} và tổng tiền tối đa {budget} đồng. Một điều thiếu cũng thôi, giữ nguyên giúp mình.',
]
availability = {
    'grocery': 'vẫn còn bán mặt hàng đó',
    'ecommerce': 'vẫn còn bán mặt hàng đó',
    'parking': 'vẫn còn chỗ trống ở bãi đó',
    'train_bus_tickets': 'vẫn còn đủ {q} chỗ trên chuyến đó',
    'event_tickets': 'vẫn còn đủ {q} vé chương trình này',
}
logic = 'và đồng thời cả hai một điều kiện còn đủ thiếu được đúng đạt không hổng quá vượt hơn bằng dưới thấp tối đa nhất trong ngoài dừng bỏ chỉ nếu thì trước sau giữ nguyên làm phải kiểm tra giá tình trạng'.split()
for path in source.glob('*.yaml'):
    data = json.loads(path.read_text())
    if path.stem in availability:
        data['budget_availability'] = {
            'phrases': phrases,
            'availability': availability[path.stem],
            'logic_words': logic,
            'unit': data['total_budget']['unit'],
        }
        data['c24_provenance'] = 'C-authored joint budget and capacity conditions; U2 invented state and catalog observations; no corpus sentences.'
    (target / path.name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
print('Five apps, twenty authored joint-condition phrasings each')

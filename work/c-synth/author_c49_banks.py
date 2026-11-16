"""Independently authored pantry reserve wording for the U2 fixture extension."""
import json
import shutil
from pathlib import Path

target = Path('work/c-synth/c49-banks')
shutil.copytree('work/c-synth/c48-banks', target)
p = target / 'pantry.yaml'
bank = json.loads(p.read_text())
bank['pantry_reserve'] = {
    'unknown': [
        'Xem tủ bếp giùm mình, nếu {name} còn hơn {retained} {unit} thì ghi đã dùng phần dư, bằng hoặc ít hơn thì giữ nguyên.',
        'Ờ, tra lượng {name} trong tủ, mình dùng phần vượt {retained} {unit}; chỉ trừ phần vượt đó nếu có nha.',
        'Kiểm tra đồ bếp nhé, {name} dư so với {retained} {unit} bao nhiêu thì ghi nhận đã dùng bấy nhiêu, không dư thì thôi.',
        'Mở danh sách tủ bếp, nếu có {name} trên mức {retained} {unit} thì trừ phần dư đã dùng, còn lại đừng đổi.',
        'Tra giúp lượng {name}, chừa ít nhất {retained} {unit} rồi ghi dùng hết phần dư; đang thiếu hoặc vừa đủ thì khỏi trừ.',
        'Bạn coi tủ bếp trước, {name} vượt {retained} {unit} mới ghi dùng phần vượt, hổng có dư thì để yên nghen.',
        'Cho xem đồ trong tủ, mình đã dùng phần {name} dư trên {retained} {unit}; nếu không có phần dư thì không sửa gì.',
        'À, kiểm tra {name} còn bao nhiêu; trên {retained} {unit} thì ghi đã dùng phần chênh lệch, dưới hoặc bằng thì thôi.',
        'Coi danh sách tủ bếp giùm, chỉ giảm {name} về mức {retained} {unit} nếu lượng hiện tại lớn hơn mức đó.',
        'Tra tủ bếp nha, mình dùng phần {name} dư sau khi chừa {retained} {unit}; có dư mới ghi trừ nhé.',
        'Xem lượng {name} còn trong tủ, ghi đã dùng phần vượt mức giữ {retained} {unit}, không vượt thì giữ nguyên.',
        'Bạn kiểm tra tủ, {name} nhiều hơn {retained} {unit} thì trừ đúng phần đã dùng ở trên mức đó; ít hơn thì thôi.',
        'Mình chừa {retained} {unit} {name}, nhờ tra tủ rồi ghi đã dùng toàn bộ phần dư nếu có.',
        'Coi lượng {name} trong danh sách đồ bếp, nếu dư hơn {retained} {unit} thì ghi dùng phần dư giùm tui.',
        'Mở tủ bếp xem số lượng {name}; chỉ phần trên {retained} {unit} mới ghi đã dùng, các món khác để nguyên.',
        'Tra đồ bếp trước nha, tổng {name} mà hơn {retained} {unit} thì ghi dùng bớt đúng phần hơn, không hơn thì thôi.',
        'Kiểm tra lượng {name} cho tôi, ghi dùng phần chênh trên {retained} {unit}; không có món đó hoặc không dư thì bỏ qua.',
        'Xem tủ bếp rồi trừ phần {name} đã dùng vượt mức chừa {retained} {unit}; chỉ trừ khi số lượng lớn hơn mức chừa.',
        'Tui muốn tra tủ bếp, giữ tối thiểu {retained} {unit} {name}, phần dư mới ghi nhận đã dùng nghen.',
        'Nhờ liệt kê đồ bếp rồi ghi đã dùng phần {name} trên mức {retained} {unit}; bằng hoặc dưới mức đó thì giữ nguyên.'
    ],
    'known': [
        'Theo danh sách tủ bếp vừa xem, ghi đã dùng phần {name} vượt {retained} {unit}; không vượt thì để nguyên nhé.',
        'Có lượng đồ bếp ở trên rồi, chừa {retained} {unit} {name}, chỉ phần dư mới ghi đã dùng nha.',
        'Ờ, lấy số {name} vừa đọc, nếu hơn {retained} {unit} thì trừ phần đã dùng vượt mức ấy, bằng hoặc ít hơn thì thôi.',
        'Dựa danh sách vừa có, {name} dư so với {retained} {unit} bao nhiêu thì ghi dùng bấy nhiêu, không dư thì khỏi sửa.',
        'Theo kết quả trên, mình giữ ít nhất {retained} {unit} {name}, ghi dùng hết phần dư nếu có nhé.',
        'Tủ bếp vừa trả về rồi, chỉ giảm lượng {name} về {retained} {unit} nếu đang nhiều hơn, không thì giữ nguyên.',
        'Lấy lượng {name} trong kết quả vừa đọc, phần trên {retained} {unit} thì ghi nhận đã dùng giùm.',
        'Mình chốt theo danh sách ở trên: chừa {retained} {unit} {name}, có dư mới ghi trừ phần đã dùng.',
        'Bạn dùng số {name} vừa xem nha, vượt {retained} {unit} thì ghi đã dùng phần vượt, không vượt thì thôi.',
        'À, kết quả tủ bếp đã có, đừng giảm {name} xuống dưới {retained} {unit}; chỉ ghi dùng phần dư trên mức đó.',
        'Với danh sách vừa trả, {name} hơn {retained} {unit} thì ghi dùng đúng phần hơn, các món khác đừng sửa.',
        'Theo lượng đồ bếp vừa đọc, tôi đã dùng phần {name} dư trên {retained} {unit}; nếu không dư thì không thay đổi.',
        'Danh sách ở trên có {name} thì so với {retained} {unit}, chỉ ghi dùng phần chênh lệch dương thôi nghen.',
        'Dựa vào tủ bếp vừa xem, mình chừa {retained} {unit} {name}, ghi dùng phần còn dư nếu có.',
        'Bạn đã đọc lượng rồi, {name} mà nhiều hơn {retained} {unit} thì trừ đúng phần dư đã dùng nha.',
        'Coi kết quả vừa có, {name} bằng hoặc dưới {retained} {unit} thì giữ nguyên; trên mức ấy thì ghi dùng phần vượt.',
        'Lấy số lượng {name} đã thấy, ghi dùng bớt đến khi còn {retained} {unit}, nhưng chỉ khi ban đầu nhiều hơn nhé.',
        'Theo tủ bếp ở trên, chỉ ghi đã dùng phần {name} còn dư sau khi chừa {retained} {unit}, không dư thì thôi.',
        'Tui chọn giữ tối thiểu {retained} {unit} {name}; dựa số vừa đọc, phần trên mức giữ mới ghi dùng hết nghen.',
        'Với lượng {name} vừa nhận được, trừ {retained} {unit} mà còn dương thì ghi dùng phần dương đó, không thì bỏ qua.'
    ],
    'history': [
        'Đọc giúp tôi danh sách đồ bếp với số lượng còn nhé.',
        'Mình muốn coi tủ bếp đang có gì và còn bao nhiêu.',
        'Tra đồ trong tủ cùng đơn vị và số lượng cho tui nghen.',
        'Bạn liệt kê các món hiện có trong tủ bếp giùm.',
        'À, cho xem lượng của từng món đồ bếp đang giữ.',
        'Coi tủ bếp hiện tại, đọc tên và số lượng từng món nha.',
        'Nhờ tra danh sách đồ còn trong tủ cùng lượng của chúng.',
        'Bạn mở danh sách tủ bếp để mình xem số lượng.',
        'Cho tôi kiểm tra đồ bếp còn những món nào nhé.',
        'Ờ, đọc tất cả đồ trong tủ với lượng còn lại giúp tôi.',
        'Mình cần xem tên món, đơn vị và lượng đang còn trong bếp.',
        'Liệt kê đồ dự trữ trong tủ bếp giùm mình nha.',
        'Tui muốn biết lượng của mấy món đang có trong tủ.',
        'Tra giúp danh sách đồ bếp hiện giờ và số lượng của chúng.',
        'Bạn coi đồ tủ bếp rồi đọc từng món kèm lượng nghen.',
        'Mở tủ bếp cho mình xem các món và lượng còn lại.',
        'Kiểm tra kho đồ bếp, đọc các món hiện có giúp nhé.',
        'Cho mình coi toàn bộ đồ trong tủ cùng số lượng nha.',
        'Nhờ bạn liệt kê tủ bếp để tôi biết mỗi món còn bao nhiêu.',
        'Xem danh sách nguyên liệu đang giữ và lượng của từng món.'
    ],
    'logic_words': ['dư', 'vượt', 'giữ', 'chừa', 'ít nhất', 'tối thiểu', 'trừ', 'dùng', 'phần', 'bằng', 'dưới', 'chênh lệch', 'dương', 'toàn bộ']
}
assert all(len(set(bank['pantry_reserve'][mode])) >= 20 for mode in ('unknown', 'known', 'history'))
p.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + '\n')
print('60 independently authored pantry reserve/history phrasings added')

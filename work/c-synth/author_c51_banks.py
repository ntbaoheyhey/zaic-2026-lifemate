"""Author C-only habit date boundaries without copying training sentences."""
import json
import shutil
from pathlib import Path

target = Path('work/c-synth/c51-banks')
shutil.copytree('work/c-synth/c50-banks', target)
path = target / 'habit_tracker.yaml'
bank = json.loads(path.read_text())
bank['habit_day_guard'] = {
    'unknown': [
        'Xem thói quen {name} giúp mình, nếu {day} chưa ghi thì ghi hoàn thành, ghi rồi thì thôi nha.',
        'Ờ, kiểm tra ngày ghi của {name}; {day} còn thiếu thì đánh dấu, đừng ghi lặp nhé.',
        'Coi {name} đã được ghi cho {day} chưa, chưa thì ghi một lần giùm mình.',
        'Mở danh sách thói quen, {name} mà chưa ghi {day} thì ghi, có rồi thì giữ nguyên.',
        'Nhờ xem {name}, thiếu lần hoàn thành của {day} mới ghi thêm nghen.',
        'Tui muốn ghi {name} cho {day}, nhưng kiểm tra trước, đã ghi rồi thì hổng ghi nữa.',
        'Tra ngày gần nhất của {name}; nếu chưa có {day} thì ghi hoàn thành cho ngày đó.',
        'À, {name} làm xong rồi, xem {day} đã đánh dấu chưa; chưa có mới đánh dấu nha.',
        'Kiểm tra giúp mục {name}, {day} chưa được ghi thì ghi lại, còn có thì bỏ qua.',
        'Coi thử {name} cho {day}, chỉ thêm lần hoàn thành nếu ngày ấy chưa ghi.',
        'Xem danh sách giúp mình, ghi hoàn thành {name} của {day} trừ khi đã có rồi.',
        'Thói quen {name} đó, tra trước rồi ghi {day} nếu chưa ghi nghen.',
        'Nhờ bạn xem {name} có lần ghi {day} chưa, có thì thôi, chưa có thì ghi dùm.',
        'Mình hoàn thành {name} rồi; kiểm tra {day}, còn thiếu lần ghi mới bổ sung.',
        'Mở mục thói quen lên, xem {name} của {day}, có rồi thì thôi, chưa có thì ghi hoàn thành nhé.',
        'Giúp mình ghi {name} cho {day} nếu chưa ghi, nhớ coi danh sách trước nhé.',
        'Kiểm tra ngày ghi gần nhất của {name}, chỉ ghi hoàn thành {day} khi chưa được ghi.',
        'Tui nhờ tra {name} rồi ghi cho {day}; hễ ngày đó đã có thì giữ nguyên nghen.',
        'Coi lại danh sách thói quen, {name} thiếu {day} thì ghi hoàn thành giùm.',
        'Bạn xem {name} trước nha, chưa ghi {day} thì thêm lần hoàn thành, ghi rồi thì khỏi.',
    ],
    'known': [
        'Theo danh sách vừa xem, {name} chưa ghi {day} thì ghi hoàn thành, có rồi thì thôi.',
        'Ờ, dựa vào ngày ghi ở trên, bổ sung {name} cho {day} nếu còn thiếu nha.',
        'Kết quả đã có rồi, {name} mà chưa ghi {day} thì ghi một lần nghen.',
        'Nhìn ngày vừa tra của {name}, chưa ghi {day} thì đánh dấu giúp, ghi rồi thì giữ nguyên.',
        'Tui coi danh sách rồi; {name} thiếu {day} thì ghi, có thì hổng cần thêm.',
        'Dựa trên thông tin lúc nãy, ghi hoàn thành {name} của {day}, trừ khi đã ghi rồi.',
        'Mục {name} vừa thấy đó, nếu chưa có lần ghi {day} thì thêm giùm mình.',
        'Có ngày ghi gần nhất ở trên rồi, bổ sung {name} cho {day} khi ngày đó chưa ghi.',
        'À, theo kết quả vừa rồi, {name} của {day} chưa được đánh dấu thì đánh dấu nha.',
        'Từ danh sách bạn vừa trả, chỉ ghi {name} cho {day} nếu chưa có lần ghi ấy.',
        'Ngày ghi của {name} mình thấy rồi, {day} chưa có thì ghi, có thì bỏ qua.',
        'Dựa theo danh sách lúc nãy nghen, ghi {name} của {day} nếu chưa ghi thôi.',
        'Theo thông tin đã tra, {name} thiếu lần hoàn thành {day} thì ghi dùm tui.',
        'Kết quả ở trên đủ rồi, {name} cho {day} có thì thôi, chưa có mới ghi.',
        'Nhìn mục {name} vừa mở, thêm lần hoàn thành {day} nếu ngày ấy còn chưa ghi.',
        'Mình chốt theo danh sách vừa xem: chưa ghi {name} của {day} thì ghi một lần.',
        'Theo ngày ghi bạn vừa báo, hãy ghi {name} cho {day} nếu chưa được ghi nha.',
        'Mục thói quen {name} ở trên, nếu {day} đã ghi thì để nguyên, chưa ghi thì thêm.',
        'Tui dựa vào kết quả vừa nhận, ghi {name} cho {day} nếu ngày đó còn chưa ghi nghen.',
        'Dùng thông tin vừa có để ghi hoàn thành {name} của {day}, nếu có lần ghi ấy rồi thì thôi.',
    ],
    'history': [
        'Mở danh sách thói quen để mình coi ngày ghi gần nhất của {name}.',
        'Cho mình xem các thói quen cùng ngày đã ghi, mình đang tìm {name}.',
        'Tra danh sách giúp tui, coi thói quen {name} được ghi lần gần nhất khi mô.',
        'Ờ, xem mục {name} trong danh sách thói quen và ngày ghi mới nhất nha.',
        'Lấy danh sách thói quen giúp mình, có cả ngày ghi của {name} nhé.',
        'Mình cần biết ngày ghi gần nhất của {name}, mở danh sách giùm.',
        'Coi danh sách các thói quen nghen, mình muốn xem lần ghi mới nhất của {name}.',
        'Nhờ bạn tra mục thói quen {name}, cho mình xem ngày đã ghi gần nhất.',
        'Mở danh sách lên nha, mình cần xem thông tin ngày ghi của {name}.',
        'Cho tui coi {name} trong danh sách, ngày ghi gần nhất là ngày mô rứa.',
        'Đưa mình danh sách thói quen hiện tại để coi ngày ghi của {name}.',
        'Mình tìm {name}, lấy danh sách và ngày ghi gần đây cho mình nhé.',
        'Tra giúp danh sách thói quen, mình muốn biết {name} đã ghi ngày nào gần nhất.',
        'À, xem thông tin {name} giúp, nhất là ngày đã đánh dấu gần nhất.',
        'Lấy các thói quen ra cho mình coi, tìm mục {name} và lần ghi cuối nha.',
        'Mở phần danh sách thói quen giùm, mình cần kiểm tra ngày ghi cuối của {name}.',
        'Danh sách thói quen đâu, cho mình nhìn {name} với ngày ghi mới nhất nhé.',
        'Nhờ coi lại {name} trong danh sách, báo thông tin ngày đã ghi giùm tui.',
        'Tui cần xem ngày ghi gần nhất của thói quen {name}, tra danh sách nghen.',
        'Cho xem danh sách thói quen trước, mình muốn kiểm tra lần ghi mới nhất của {name}.',
    ],
    'logic_words': ['nếu', 'chưa', 'đã', 'rồi', 'không', 'hổng', 'thì', 'trừ', 'chỉ', 'thiếu', 'có', 'ghi', 'hoàn thành', 'ngày', 'gần nhất', 'lần', 'thôi', 'giữ nguyên', 'bỏ qua'],
}
assert all(len(set(bank['habit_day_guard'][mode])) >= 20 for mode in ('known', 'unknown', 'history'))
path.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + '\n')
print('C51 authored habit forms: unknown20, known20, history20')

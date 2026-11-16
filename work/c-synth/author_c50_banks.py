"""Independently authored recipe directions and conditional-save wording."""
import json
import shutil
from pathlib import Path

target = Path('work/c-synth/c50-banks')
shutil.copytree('work/c-synth/c49-banks', target)
p = target / 'recipes.yaml'
bank = json.loads(p.read_text())
bank['recipe_detail_guard'] = {
 'unknown': [
  'Mở cách làm {name} giùm mình, nếu không cần {equipment} và chưa lưu thì lưu lại nha.',
  'Tìm hướng dẫn món {name}, chỉ lưu khi chưa có trong mục đã lưu và cách làm không dùng {equipment}.',
  'Ờ, xem các bước của {name}; hễ cần {equipment} thì thôi, không cần và chưa lưu mới lưu nhé.',
  'Tra cách làm {name} nghen, hổng dùng {equipment} thì lưu nếu chưa lưu rồi.',
  'Cho mình coi hướng dẫn {name}, có bước dùng {equipment} thì bỏ qua, còn không thì lưu nếu chưa có.',
  'Mở chi tiết công thức {name}, kiểm tra có dùng {equipment} không; không dùng thì lưu lần đầu thôi.',
  'Xem công thức {name} dùm tui, món này không cần {equipment} mới lưu, đã lưu rồi thì khỏi làm nữa.',
  'Tìm rồi mở cách nấu {name}; chỉ thêm vào mục đã lưu nếu chưa lưu và không phải dùng {equipment}.',
  'Mình muốn xem các bước làm {name}, nếu làm được mà không cần {equipment} thì lưu, trừ khi đã lưu rồi.',
  'À, tra hướng dẫn {name} trước, chưa lưu và không có bước dùng {equipment} thì lưu giúp nhé.',
  'Coi cách làm {name} cho tôi, đừng lưu món cần {equipment}, món không cần thì lưu nếu còn chưa lưu.',
  'Bạn mở hướng dẫn {name}, kiểm tra thiết bị cần dùng; không cần {equipment} và chưa lưu thì lưu nha.',
  'Cho xem toàn bộ bước làm {name}, chỉ lưu công thức chưa lưu mà không sử dụng {equipment}.',
  'Tra chi tiết món {name} nhé, cần {equipment} thì khỏi lưu; không cần thì lưu nhưng đừng lưu lại cái đã có.',
  'Tui cần coi cách làm {name}, lưu giùm nếu chưa lưu và các bước không đòi {equipment} nghen.',
  'Mở công thức {name} dùm, có dùng {equipment} thì để đó, không dùng thì lưu nếu chưa từng lưu.',
  'Tìm các bước nấu {name} và xem tình trạng lưu, chưa lưu mới thêm với điều kiện không dùng {equipment}.',
  'Xem hướng dẫn chi tiết {name}; nếu nó cần {equipment} hoặc đã lưu thì thôi, ngoài hai trường hợp đó mới lưu.',
  'Nhờ tra cách làm {name}, mình chỉ lưu món không cần {equipment}; lưu rồi thì giữ nguyên nhé.',
  'Đọc các bước của {name} giúp mình, không cần {equipment} thì lưu vào danh sách nếu chưa có công thức ấy.'
 ],
 'known': [
  'Theo cách làm {name} vừa mở, không cần {equipment} và chưa lưu thì lưu lại nha.',
  'Có hướng dẫn {name} ở trên rồi, chỉ lưu nếu nó không dùng {equipment} và chưa được lưu.',
  'Ờ, dựa vào chi tiết {name} vừa xem, cần {equipment} thì thôi, không cần và chưa lưu thì lưu nhé.',
  'Tui coi cách làm {name} rồi, hổng dùng {equipment} thì lưu nếu chưa lưu nghen.',
  'Lấy các bước {name} ở trên làm căn cứ, không có bước dùng {equipment} và chưa lưu thì lưu giùm.',
  'Theo thông tin vừa trả, chỉ thêm {name} vào mục đã lưu khi không cần {equipment} và chưa lưu trước đó.',
  'Dùng kết quả vừa xem về {name}, lưu nếu chưa có trong mục đã lưu và không sử dụng {equipment}.',
  'Cách làm {name} đã hiện rồi, cần {equipment} thì bỏ qua, còn không thì lưu lần đầu thôi.',
  'À, dựa vào hướng dẫn {name} trên đó, không cần {equipment} mới lưu, đã lưu rồi thì giữ nguyên.',
  'Theo các bước của {name} vừa đọc, nếu không đòi {equipment} thì lưu giúp, miễn là chưa lưu.',
  'Mình chốt theo chi tiết {name} ở trên: cần {equipment} hoặc đã lưu thì thôi, còn lại lưu nhé.',
  'Kết quả mở {name} có rồi, chưa lưu và không dùng {equipment} thì thêm vào mục đã lưu giùm.',
  'Bạn dựa hướng dẫn {name} vừa lấy, lưu khi món không cần {equipment} và chưa được lưu thôi nha.',
  'Với công thức {name} vừa xem, chỉ ghi vào danh sách đã lưu nếu chưa có và không cần {equipment}.',
  'Theo chi tiết món {name} đó, nếu chưa lưu mà cách làm không dùng {equipment} thì lưu nghen.',
  'Lấy phần cách làm {name} đã mở, hễ có dùng {equipment} thì đừng lưu, không dùng mới lưu nếu chưa có.',
  'Dựa vào thông tin {name} ở trên nhé, lưu giùm khi không cần {equipment}; cái đã lưu thì khỏi làm lại.',
  'Từ hướng dẫn vừa nhận của {name}, món không phải dùng {equipment} và chưa lưu thì mình muốn lưu.',
  'Có cách làm và tình trạng lưu {name} rồi, chỉ lưu mới nếu không cần {equipment} nha.',
  'Theo kết quả vừa rồi của {name}, hổng cần {equipment} thì lưu dùm, trừ trường hợp đã lưu sẵn.'
 ],
 'history': [
  'Tìm rồi mở cách làm {name} giúp mình, cho biết đã lưu chưa.',
  'Tra chi tiết {name} cùng tình trạng lưu giùm nhé.',
  'Mình muốn coi các bước làm {name} và xem đã lưu chưa.',
  'Mở hướng dẫn {name} nha, kiểm tra luôn có trong mục đã lưu không.',
  'Tui cần xem cách nấu {name}, nói luôn đã lưu món đó chưa nghen.',
  'Bạn tìm công thức {name} rồi mở hướng dẫn với tình trạng lưu.',
  'Cho xem chi tiết cách làm {name}, bao gồm việc đã lưu hay chưa.',
  'Xem các bước {name} dùm, mình cũng muốn biết đã lưu chưa.',
  'Mở công thức {name}, đọc cách làm và tình trạng lưu nha.',
  'Tra hướng dẫn món {name} cho tôi, kiểm tra nó đã được lưu chưa.',
  'Ờ, tìm {name} rồi mở phần cách làm, xem có lưu sẵn chưa.',
  'Nhờ bạn mở các bước của {name} với thông tin đã lưu.',
  'Tìm giúp công thức {name}, mình cần cả hướng dẫn lẫn tình trạng lưu.',
  'Coi chi tiết {name} nghen, có lưu từ trước chưa bạn kiểm tra luôn.',
  'À, mở cách làm {name} và xem danh sách đã lưu có nó không.',
  'Cho mình đọc hướng dẫn {name}, kèm việc lưu hay chưa lưu nhé.',
  'Tìm cách nấu {name} rồi mở chi tiết và xem đã lưu chưa.',
  'Tra công thức {name}, mở đủ các bước và kiểm tra lưu sẵn hay chưa.',
  'Bạn coi cách làm {name} cùng trạng thái lưu giùm tui.',
  'Mở phần hướng dẫn chi tiết của {name}, báo luôn đã lưu chưa nha.'
 ],
 'logic_words': ['cần', 'dùng', 'đòi', 'thiết bị', 'lưu', 'trước', 'sẵn', 'chưa', 'đã', 'không', 'hổng', 'trừ', 'hoặc', 'ngoài', 'lần đầu', 'mới', 'chỉ', 'cách làm', 'các bước']
}
assert all(len(set(bank['recipe_detail_guard'][mode])) >= 20 for mode in ('unknown','known','history'))
p.write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
print('60 recipe-detail guard phrasings authored')

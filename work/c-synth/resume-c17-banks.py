import json
from pathlib import Path
frames = [
    '{lookup} Mình cần kiểm tra điều kiện trước: nếu {predicate}, bạn mới {request} Còn không thì cứ để nguyên.',
    '{lookup} Khoan làm vội nha, phải chắc là {predicate} đã; đúng vậy thì {request}',
    'Mình có một yêu cầu kèm điều kiện. {lookup} Khi nào thấy {predicate} thì {request}',
    '{lookup} Bạn đối chiếu giúp mình: {predicate} thì làm việc này, {request} Không khớp thì thôi.',
    'Ờ, mình chưa muốn làm ngay. {lookup} Xác nhận được {predicate} rồi hãy {request}',
    '{lookup} Nhớ kiểm tra trước nghen. Chỉ trong trường hợp {predicate} mới làm tiếp: {request}',
    'Giùm mình coi một chút đã. {lookup} Nếu đúng là {predicate} thì làm luôn việc sau: {request}',
    '{lookup} Thấy {predicate} thì bạn làm giúp mình bước tiếp theo nha: {request} Nếu hổng đúng thì dừng ở đó.',
    'Mình muốn bạn xem điều kiện này trước khi thao tác. {lookup} Phải có {predicate} thì mới {request}',
    '{lookup} Mình đồng ý làm nếu {predicate}; khi đó {request} Ngoài trường hợp ấy thì không làm thêm.',
    'Coi kỹ dùm mình nha. {lookup} Hễ xác nhận {predicate} thì tiếp tục giúp: {request}',
    '{lookup} Việc cần làm phụ thuộc vào kết quả vừa xem: nếu {predicate} thì {request}',
    'À, làm theo thứ tự này nhé. {lookup} Kiểm tra thấy {predicate} rồi thì {request}',
    '{lookup} Mình chỉ nhờ bạn làm tiếp lúc {predicate} thôi, cụ thể là {request}',
    'Chưa chắc đã cần thao tác đâu. {lookup} Trường hợp {predicate} thì mới {request}',
    '{lookup} Điều kiện để làm là {predicate}. Đạt điều kiện đó thì {request} Không đạt cứ giữ nguyên.',
    'Nhờ bạn xem rồi quyết định theo điều kiện của mình. {lookup} Nếu {predicate} thì {request}',
    '{lookup} Mình muốn kiểm tra xong mới làm: khi thấy {predicate} thì bạn {request}',
    'Giờ mình cần bạn kiểm tra trước đã nha. {lookup} Chỉ khi {predicate} mới tiếp tục: {request}',
    '{lookup} Có đúng là {predicate} thì làm giúp mình chuyện này: {request} Hổng đúng thì không cần làm.',
    'Bạn đừng bỏ qua bước xem trước nha. {lookup} Xong, nếu {predicate} thì {request}',
    '{lookup} Mình đặt điều kiện {predicate}; nếu kết quả đáp ứng thì {request}',
    'Nhờ bạn kiểm tra giúp, rồi hãy tính tới việc tiếp theo. {lookup} Nếu {predicate} thì {request}',
    '{lookup} Làm tiếp hay không tùy vào việc {predicate}. Đúng như vậy thì {request}',
    'Mình muốn làm việc này có điều kiện nghen. {lookup} Phải đúng {predicate}, rồi mới {request}',
    '{lookup} Nếu kết quả cho thấy {predicate} thì bạn thực hiện giúp mình: {request}',
    'Để chắc ăn, bạn xem trước dùm tôi. {lookup} Thỏa điều kiện {predicate} thì {request}',
    '{lookup} Nhớ giùm, chỉ làm việc sau nếu {predicate}: {request} Không thỏa thì thôi nha.',
    'Bạn kiểm tra hộ mình một lượt nha. {lookup} Nếu thấy {predicate}, mình nhờ bạn {request}',
    '{lookup} Mình chỉ cho làm tiếp khi {predicate}, lúc đó hãy {request} Nếu khác thì cứ dừng lại.',
]
for folder in ('c17-banks','c18-banks','banks'):
 for path in (Path('work/c-synth')/folder).glob('*.yaml'):
  data=json.loads(path.read_text())
  current=data['families']['conditions']
  current.extend(x for x in frames if x not in current)
  path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
print('Added',len(frames),'condition frames per app to current/c17/c18 bank sets; solvers unchanged.')

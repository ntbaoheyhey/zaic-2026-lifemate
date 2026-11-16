"""Broaden natural retention requests after a strict near-duplicate rejection."""
import json
from pathlib import Path

p = Path('work/c-synth/c48-banks/stocks.yaml')
bank = json.loads(p.read_text())
forms = bank['portfolio_reserve']
forms['conditional_unknown'] += [
    'Làm giúp mình thế này nhé: tra danh mục, phần {symbol} nào vượt mốc {retained} cổ phiếu thì đặt bán thị trường đúng phần đó.',
    'Tui chưa biết lượng {symbol} đang có; coi danh mục rồi bán thị trường phần vượt {retained} cổ phiếu, chưa tới mốc thì thôi.',
    'Vào danh mục tính giùm lượng {symbol} dư sau khi dành {retained} cổ phiếu; số dư dương thì bán một lệnh thị trường.',
    'Mục tiêu của tôi là còn ít nhất {retained} cổ phiếu {symbol}. Tra danh mục rồi bán hết phần vượt mục tiêu bằng lệnh thị trường.',
    'Lấy số lượng từ danh mục giúp nhé; {symbol} có hơn {retained} cổ phiếu mới bán phần hơn, dùng giá thị trường.',
    'Mình chỉ giữ mức {retained} cổ phiếu cho mã {symbol}; xem danh mục rồi bán thị trường phần vượt, chưa đủ mức thì khỏi làm.',
    'Danh mục đang có lượng {symbol} thế nào bạn tra giùm; dành lại {retained} cổ phiếu rồi bán thị trường phần dư nếu có.',
    'Đừng đụng các mã khác nha. Đọc danh mục, riêng {symbol} thì bán phần hơn {retained} cổ phiếu bằng lệnh thị trường.',
    'Mã {symbol} mình đặt sàn giữ lại {retained} cổ phiếu; sau khi tra danh mục, hãy bán thị trường đúng lượng vượt sàn đó.',
    'Bạn tính tổng {symbol} từ danh mục trước. Lớn hơn {retained} cổ phiếu thì đặt một lệnh bán thị trường bằng tổng trừ mức ấy.',
    'Coi danh mục hiện tại cho tui, dư {symbol} so với mức {retained} cổ phiếu thì bán toàn bộ số dư theo thị trường nghen.',
    'Giữ nguyên danh mục nếu {symbol} không hơn {retained} cổ phiếu; bạn xem giúp, còn hơn thì bán phần chênh bằng lệnh thị trường.',
    'Tôi cần kiểm tra danh mục và thu bớt {symbol}: chỉ bán thị trường phần vượt mức {retained} cổ phiếu thôi nhé.',
    'Chừa một phần {symbol} là {retained} cổ phiếu nha; bạn tra danh mục, có phần nào dư ra thì bán bằng lệnh thị trường.',
    'Tra danh mục cho mình rồi xử lý mã {symbol}: mức để dành là {retained} cổ phiếu, bán thị trường toàn bộ phần vượt mức đó.',
    'Trước hết xem các lượng {symbol} trong danh mục; nếu cộng lại hơn {retained} cổ phiếu thì bán phần chênh theo thị trường giùm.',
    'Tôi muốn giảm lượng {symbol} xuống {retained} cổ phiếu nếu đang cao hơn. Tra danh mục để đặt lệnh bán thị trường đúng phần giảm.',
    'Coi tổng {symbol} giùm mình, chỉ khi dư trên mốc {retained} cổ phiếu mới tạo một lệnh thị trường bán phần dư ấy.',
    'Đọc danh mục xong, nếu {symbol} vượt {retained} cổ phiếu thì giữ mức đó và đặt bán thị trường phần còn lại; không vượt thì thôi.',
    'Nhờ tra số {symbol} hiện có và giữ tối thiểu {retained} cổ phiếu. Toàn bộ lượng vượt mức tối thiểu đem đặt bán thị trường nha.'
]
forms['conditional_known'] += [
    'Số liệu bạn vừa đọc đủ rồi: riêng {symbol} bán thị trường phần vượt mốc {retained} cổ phiếu, chưa vượt thì giữ nguyên.',
    'Từ danh mục đó tính phần {symbol} còn dư sau khi dành {retained} cổ phiếu; phần dư dương thì bán một lệnh thị trường nhé.',
    'Mục tiêu là còn ít nhất {retained} cổ phiếu {symbol}. Theo danh mục trên, bán thị trường toàn bộ phần vượt mục tiêu nếu có.',
    'Mình không đổi các mã khác. Căn cứ lượng đã xem, riêng {symbol} bán phần hơn {retained} cổ phiếu theo giá thị trường.',
    'Kết quả danh mục đã rõ rồi nha; {symbol} giữ mức {retained} cổ phiếu, trên mức đó mới đặt bán thị trường phần vượt.',
    'Dùng các lượng {symbol} trong báo cáo vừa có, cộng lại rồi trừ {retained} cổ phiếu; nếu dương thì bán phần chênh theo thị trường.',
    'Chốt mốc để dành {retained} cổ phiếu cho {symbol}; danh mục vừa xem dư bao nhiêu thì đặt một lệnh bán thị trường bấy nhiêu.',
    'Báo cáo danh mục ở trên cho đủ số lượng rồi. Bán thị trường phần {symbol} dư trên {retained} cổ phiếu, không dư thì bỏ qua.',
    'Mình muốn giảm {symbol} về {retained} cổ phiếu nếu đang cao hơn; lấy số trong danh mục vừa đọc để đặt lệnh bán thị trường phần giảm.',
    'Thông tin vừa có mà lượng {symbol} chưa hơn {retained} cổ phiếu thì thôi, còn hơn thì bán theo thị trường đúng lượng chênh.',
    'Theo số đã thấy, dành {retained} cổ phiếu {symbol} cho mình; toàn bộ phần dư còn lại mới đem bán thị trường nha.',
    'Danh mục trước đó dùng được rồi, sàn giữ {symbol} là {retained} cổ phiếu; chỉ bán thị trường lượng vượt sàn ấy.',
    'Tui chốt dựa số vừa xem: nếu {symbol} trên {retained} cổ phiếu thì bớt phần trên bằng lệnh bán thị trường nghen.',
    'Lấy kết quả danh mục làm căn cứ, giữ nguyên khi {symbol} bằng hoặc dưới {retained} cổ phiếu; dư thì bán thị trường phần dư.',
    'Ở danh mục đã đọc, tổng {symbol} trừ mức giữ {retained} cổ phiếu còn bao nhiêu thì chỉ bán phần dương theo thị trường.',
    'Bạn có số lượng rồi đó, chỉ bán thị trường phần {symbol} thừa so với mức để dành {retained} cổ phiếu, không bán xuống thấp hơn.',
    'Mã {symbol} trong kết quả ở trên, mình giữ ít nhất {retained} cổ phiếu; phần nào vượt thì gom vào một lệnh bán thị trường.',
    'Dựa báo cáo vừa xong, tôi muốn dành lại {retained} cổ phiếu {symbol}; bán thị trường số dư, nếu không dư thì cứ để vậy.',
    'Tính từ danh mục vừa trả nhé, {symbol} nhiều hơn {retained} cổ phiếu bao nhiêu thì đặt bán thị trường phần đó thôi.',
    'Từ lượng {symbol} đã đọc, bán theo thị trường đúng phần vượt ngưỡng {retained} cổ phiếu; ngưỡng chưa đạt thì giữ nguyên nha.'
]
assert all(len(set(forms[key])) >= 40 for key in ('conditional_unknown', 'conditional_known'))
p.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + '\n')
print('40 additional retention requests authored; duplicate thresholds unchanged')

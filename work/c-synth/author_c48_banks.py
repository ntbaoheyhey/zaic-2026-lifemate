"""Add independently authored retained-quantity wording to C's existing banks."""
import json
import shutil
from pathlib import Path

target = Path('work/c-synth/c48-banks')
shutil.copytree('work/c-synth/c47-banks', target)
p = target / 'stocks.yaml'
bank = json.loads(p.read_text())
bank['portfolio_reserve'] = {
    'conditional_unknown': [
        'Xem danh mục rồi bán phần {symbol} vượt quá {retained} cổ phiếu theo giá thị trường; bằng hoặc ít hơn thì thôi nha.',
        'Ờ, tra số {symbol} đang giữ, chừa lại {retained} cổ phiếu rồi bán phần dư bằng một lệnh thị trường, không dư thì đừng bán.',
        'Kiểm tra danh mục giúp tôi, chỉ bán lượng {symbol} nhiều hơn mức {retained} cổ phiếu bằng lệnh thị trường.',
        'Mở danh mục ra coi, nếu tổng {symbol} trên {retained} cổ phiếu thì bán phần vượt đó theo thị trường, còn lại giữ nguyên.',
        'Bạn tra tổng lượng {symbol} cho mình; giữ lại ít nhất {retained} cổ phiếu và bán toàn bộ phần dư theo giá thị trường.',
        'Coi danh mục giùm tui, {symbol} có dư so với {retained} cổ phiếu mới bán phần dư bằng lệnh thị trường nghen.',
        'Tra danh mục nhé, lượng {symbol} trừ đi {retained} cổ phiếu mà còn dương thì bán đúng phần chênh lệch theo thị trường.',
        'Xem tổng số {symbol} tôi có, bán theo thị trường sao cho còn {retained} cổ phiếu; đang có bằng hoặc ít hơn thì khỏi bán.',
        'Mình muốn xem danh mục, rồi đặt một lệnh thị trường bán phần {symbol} trên mức giữ lại {retained} cổ phiếu nếu có.',
        'À, kiểm tra lượng {symbol} giúp; đừng bán xuống dưới {retained} cổ phiếu, chỉ bán phần thừa theo giá thị trường.',
        'Bạn mở danh mục và cộng hết số {symbol}; chỉ phần vượt {retained} cổ phiếu mới đem bán bằng lệnh thị trường.',
        'Tra lượng {symbol} đang sở hữu, dư hơn {retained} cổ phiếu bao nhiêu thì bán bấy nhiêu theo thị trường, không dư thì thôi.',
        'Nhờ xem danh mục, mình chừa {retained} cổ phiếu {symbol}, còn dư mới đặt một lệnh thị trường bán phần đó nhé.',
        'Kiểm tra các phần {symbol} trong danh mục, cộng lại rồi bán số vượt mức {retained} cổ phiếu theo giá thị trường giùm.',
        'Cho xem danh mục trước; tổng {symbol} lớn hơn {retained} cổ phiếu thì bán phần dư theo thị trường, bằng thì giữ nguyên.',
        'Coi mình có bao nhiêu {symbol}, nếu hơn {retained} cổ phiếu thì bán bớt đúng phần hơn bằng lệnh thị trường nha.',
        'Tra danh mục giúp tôi, chỉ bán phần {symbol} còn dư sau khi chừa {retained} cổ phiếu, theo giá thị trường nhé.',
        'Mở danh mục kiểm tra {symbol}; mức cần giữ là {retained} cổ phiếu, phần vượt mới đặt lệnh bán thị trường nghen.',
        'Tui muốn coi danh mục rồi giữ ít nhất {retained} cổ phiếu {symbol}; số dư trên mức đó bán hết theo thị trường.',
        'Kiểm tra tổng {symbol} trong danh mục nha, có vượt {retained} cổ phiếu thì bán đúng phần vượt bằng một lệnh thị trường.'
    ],
    'conditional_known': [
        'Theo danh mục vừa xem, bán phần {symbol} vượt {retained} cổ phiếu bằng lệnh thị trường; không vượt thì thôi nhé.',
        'Có danh mục ở trên rồi, chừa {retained} cổ phiếu {symbol} và bán phần dư theo thị trường, không dư thì đừng bán.',
        'Ờ, tổng {symbol} bạn vừa đọc đó, chỉ bán phần trên mức giữ lại {retained} cổ phiếu theo giá thị trường nha.',
        'Dựa vào kết quả danh mục, {symbol} mà nhiều hơn {retained} cổ phiếu thì bán đúng phần hơn bằng lệnh thị trường.',
        'Lấy tổng lượng {symbol} đã thấy, giữ ít nhất {retained} cổ phiếu rồi đặt một lệnh thị trường bán phần dư nếu có.',
        'Danh mục vừa trả về có bao nhiêu {symbol}, trừ {retained} cổ phiếu; còn dương mới bán phần đó theo thị trường.',
        'Mình chốt theo danh mục trên: bán bớt {symbol} đến mức còn {retained} cổ phiếu, bằng hoặc thấp hơn thì không bán.',
        'Dùng danh mục vừa đọc nha, giữ lại {retained} cổ phiếu {symbol}, số dư trên mức đó bán theo giá thị trường.',
        'Với số {symbol} đã hiện ở trên, chỉ phần vượt {retained} cổ phiếu mới được bán bằng một lệnh thị trường.',
        'À, theo danh mục vừa có, đừng bán {symbol} xuống dưới {retained} cổ phiếu; chỉ bán phần thừa theo thị trường.',
        'Cộng các phần {symbol} trong danh mục đã xem, nếu vượt {retained} cổ phiếu thì bán phần vượt theo giá thị trường.',
        'Bạn dùng số lượng {symbol} vừa trả, hơn {retained} cổ phiếu bao nhiêu thì bán bấy nhiêu bằng lệnh thị trường nghen.',
        'Danh mục đã có rồi, tôi muốn giữ ít nhất {retained} cổ phiếu {symbol}, bán toàn bộ phần dư theo giá thị trường.',
        'Nhìn danh mục ở trên giùm tui, {symbol} dư so với {retained} cổ phiếu thì bán phần dư theo thị trường, không dư thì thôi.',
        'Theo kết quả vừa đọc, đặt một lệnh thị trường cho lượng {symbol} vượt mức giữ {retained} cổ phiếu nếu có nhé.',
        'Dựa danh mục vừa xem, tổng {symbol} bằng hoặc dưới {retained} cổ phiếu thì giữ nguyên, hơn thì bán phần hơn theo thị trường.',
        'Mình chọn giữ lại {retained} cổ phiếu {symbol}; theo danh mục đã có, chỉ bán phần vượt mức đó bằng lệnh thị trường.',
        'Bạn đã đọc danh mục rồi, lấy lượng {symbol} trừ {retained} cổ phiếu, chỉ khi còn dư mới bán phần dư theo thị trường.',
        'Với danh mục trên nha, tổng {symbol} dư hơn {retained} cổ phiếu thì bán bớt đúng phần dư theo giá thị trường.',
        'Tui chốt giữ tối thiểu {retained} cổ phiếu {symbol}; dựa kết quả vừa xem, bán phần vượt bằng một lệnh thị trường nghen.'
    ],
    'history': [
        'Đọc giúp mình danh mục và số lượng cổ phiếu hiện có.',
        'Mình muốn coi các mã đang nắm với số lượng từng phần.',
        'Tra danh mục đầu tư hiện tại, cho tôi biết lượng cổ phiếu nhé.',
        'Bạn mở danh mục rồi đọc số lượng các mã cho mình.',
        'Coi giùm tui danh mục cổ phiếu đang giữ nghen.',
        'À, xem danh mục chứng khoán hiện giờ với lượng từng mã.',
        'Liệt kê cổ phiếu mình đang có, nhớ kèm số lượng nha.',
        'Cho mình coi những khoản cổ phiếu trong danh mục.',
        'Nhờ đọc danh mục cổ phiếu cùng lượng đang sở hữu.',
        'Bạn tra toàn bộ danh mục của tôi để xem số lượng.',
        'Ờ nhé, cho coi các mã cổ phiếu mình giữ hiện tại.',
        'Xem danh mục đầu tư và đọc lượng cổ phiếu cho tui.',
        'Tra giúp số lượng cổ phiếu theo từng mã trong danh mục.',
        'Mở các khoản cổ phiếu đang sở hữu cho mình coi nha.',
        'Tôi muốn kiểm tra danh mục và lượng cổ phiếu của mình.',
        'Cho xem các phần cổ phiếu đang nắm trong danh mục nhé.',
        'Bạn đọc toàn bộ lượng cổ phiếu mình có theo danh mục.',
        'Coi danh mục hiện tại cùng số cổ phiếu của từng mã giùm.',
        'Kiểm tra danh mục đầu tư để tôi biết các lượng đang giữ.',
        'Nhờ bạn liệt kê danh mục cổ phiếu hiện giờ và số lượng.'
    ],
    'logic_words': ['danh mục', 'giữ', 'chừa', 'ít nhất', 'tối thiểu', 'dư', 'vượt', 'phần hơn', 'trừ', 'dương', 'bằng', 'dưới', 'thị trường', 'chênh lệch']
}
assert all(len(set(bank['portfolio_reserve'][key])) >= 20 for key in ('conditional_unknown', 'conditional_known', 'history'))
p.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + '\n')
print('60 independently authored reserve/history phrasings added to C banks')

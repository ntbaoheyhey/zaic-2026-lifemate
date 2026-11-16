"""Original spoken Vietnamese for catalog stock-price presence contrasts."""
import json
from pathlib import Path

source = Path('work/c-synth/c32-banks')
target = Path('work/c-synth/c33-banks')
target.mkdir(exist_ok=False)
forms = {
    'market': [
        'Ờ, đặt lệnh {side} {q} cổ phiếu {symbol} theo giá thị trường nha.',
        'Cho tôi {side} {q} cổ phiếu mã {symbol}, dùng lệnh thị trường.',
        'Mã {symbol} đó, {side} {q} cổ phiếu theo giá thị trường giùm.',
        'À, tôi chọn lệnh thị trường để {side} {q} cổ phiếu {symbol}.',
        'Nhờ đặt {side} {q} cổ phiếu {symbol}, giá thị trường nghen.',
        'Làm giúp mình lệnh thị trường {side} {q} cổ phiếu mã {symbol}.',
        'Tui muốn {side} {q} cổ phiếu {symbol} theo giá thị trường đó.',
        'Đặt ngay lệnh {side} mã {symbol}, {q} cổ phiếu, theo giá thị trường.',
        'Mình quyết {side} {q} cổ phiếu {symbol}; dùng giá thị trường nhé.',
        'Giùm mình {side} {q} cổ phiếu {symbol} bằng lệnh thị trường.',
        'Ờm, {symbol} lấy lệnh thị trường, {side} {q} cổ phiếu cho tôi.',
        'Thực hiện lệnh thị trường {side} {q} cổ phiếu {symbol} dùm mình.',
        'Bên cổ phiếu, nhờ {side} {q} cổ phiếu {symbol} theo giá thị trường.',
        'Mã mình nói là {symbol}, đặt {side} {q} cổ phiếu theo giá thị trường.',
        'Cho đặt lệnh {side} {q} cổ phiếu {symbol} theo giá thị trường nghen bạn.',
        'Tui chốt {side} {q} cổ phiếu {symbol}, dùng lệnh thị trường nha.',
        'Lệnh này {side} {q} cổ phiếu {symbol} theo giá thị trường giúp tôi.',
        'Mình cần lệnh thị trường cho {q} cổ phiếu {symbol}, chiều {side}.',
        'Dùm mình đặt lệnh {side} {q} cổ phiếu mã {symbol}, giá thị trường thôi.',
        'À đúng rồi, {side} {q} cổ phiếu {symbol} theo giá thị trường giùm nha.',
    ],
    'limit': [
        'Ờ, đặt lệnh giới hạn {side} {q} cổ phiếu {symbol}, giá {limit_price} đồng mỗi cổ phiếu nha.',
        'Cho tôi {side} {q} cổ phiếu mã {symbol} bằng lệnh giới hạn giá {limit_price} đồng một cổ phiếu.',
        'Mã {symbol} đó, đặt {side} {q} cổ phiếu với giá giới hạn {limit_price} đồng mỗi cổ phiếu giùm.',
        'À, dùng lệnh giới hạn {limit_price} đồng một cổ phiếu để {side} {q} cổ phiếu {symbol}.',
        'Nhờ đặt {side} {q} cổ phiếu {symbol}, giá giới hạn {limit_price} đồng mỗi cổ phiếu nghen.',
        'Làm giúp mình lệnh giới hạn {side} {q} cổ phiếu mã {symbol}, giá {limit_price} đồng một cổ phiếu.',
        'Tui muốn {side} {q} cổ phiếu {symbol}, đặt giá giới hạn {limit_price} đồng mỗi cổ phiếu đó.',
        'Đặt lệnh giới hạn {side} mã {symbol}, {q} cổ phiếu, giá {limit_price} đồng một cổ phiếu.',
        'Mình quyết {side} {q} cổ phiếu {symbol}; giá giới hạn là {limit_price} đồng mỗi cổ phiếu nhé.',
        'Giùm mình {side} {q} cổ phiếu {symbol} bằng lệnh giới hạn {limit_price} đồng một cổ phiếu.',
        'Ờm, {symbol} lấy lệnh giới hạn giá {limit_price} đồng mỗi cổ phiếu, {side} {q} cổ phiếu cho tôi.',
        'Thực hiện lệnh giới hạn {side} {q} cổ phiếu {symbol}, giá {limit_price} đồng một cổ phiếu dùm mình.',
        'Bên cổ phiếu, nhờ {side} {q} cổ phiếu {symbol} với giá giới hạn {limit_price} đồng mỗi cổ phiếu.',
        'Mã mình nói là {symbol}, đặt {side} {q} cổ phiếu, giá giới hạn {limit_price} đồng một cổ phiếu.',
        'Cho đặt lệnh giới hạn {side} {q} cổ phiếu {symbol}, giá {limit_price} đồng mỗi cổ phiếu nghen bạn.',
        'Tui chốt {side} {q} cổ phiếu {symbol}, lệnh giới hạn giá {limit_price} đồng một cổ phiếu nha.',
        'Lệnh này {side} {q} cổ phiếu {symbol}, đặt giá giới hạn {limit_price} đồng mỗi cổ phiếu giúp tôi.',
        'Mình cần lệnh giới hạn cho {q} cổ phiếu {symbol}, chiều {side}, giá {limit_price} đồng một cổ phiếu.',
        'Dùm mình đặt {side} {q} cổ phiếu mã {symbol}, giá giới hạn {limit_price} đồng mỗi cổ phiếu.',
        'À đúng rồi, {side} {q} cổ phiếu {symbol}, lệnh giới hạn {limit_price} đồng một cổ phiếu giùm nha.',
    ],
    'logic_words': ['lệnh', 'thị trường', 'giới hạn', 'giá', 'mỗi cổ phiếu',
                    'một cổ phiếu', 'chiều', 'đồng', 'đặt', 'thực hiện', 'mua', 'bán'],
}
for path in source.glob('*.yaml'):
    bank = json.loads(path.read_text())
    if path.stem == 'stocks':
        bank['stock_order_prices'] = forms
    (target / path.name).write_text(json.dumps(bank, ensure_ascii=False, indent=2) + '\n')
print('11 app banks retained;40 original stock-price forms added.')

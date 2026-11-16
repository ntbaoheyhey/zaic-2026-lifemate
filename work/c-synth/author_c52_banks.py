"""Author read-only inventory requests; no training sentences are copied."""
import json
import shutil
from pathlib import Path

target = Path('work/c-synth/c52-banks')
shutil.copytree('work/c-synth/c51-banks', target)
forms = {
    'parking.list_sessions': [
        'Mình muốn rà lại các lần đặt chỗ đỗ xe; lấy toàn bộ danh sách trong tài khoản cho mình xem.',
        'Mấy lượt gửi xe của tui hiện ra sao rồi, mở phần theo dõi lên coi nghen.',
        'Cho coi bản kê những lượt đỗ xe đã lưu, mình cần đối chiếu lại.',
        'Ờ, hiện các phiên đậu xe lên, cả lượt đã xong lẫn lượt còn giữ chỗ nha.',
        'Tui quên mình còn lượt đỗ xe nào đang đặt, xem danh sách phiên giúp.',
        'Mở phần lưu các lượt giữ chỗ gửi xe giúp mình, đừng thao tác thêm gì.',
        'Các lần đặt bãi của mình đang được lưu thế nào, lấy ra cho mình kiểm tra.',
        'Mình cần nhìn lại thông tin từng lượt gửi xe đã tạo trong ứng dụng.',
        'Bên đỗ xe có những phiên nào của tài khoản này, cho tui coi hết với.',
        'Để mình kiểm lại tình trạng từng lượt đậu xe, bạn lấy danh sách ra nha.',
        'À, mình chỉ xem lại các phiên gửi xe đã đăng ký, chưa muốn thay đổi gì.',
        'Cho mình biết các lượt đỗ xe đã ghi nhận trong hệ thống, lấy danh sách đầy đủ nhé.',
        'Mình đang kiểm tra phần đặt bãi, hiển thị các lượt gửi xe đã có giúp mình.',
        'Tui muốn coi lại lượt nào đã kết thúc và lượt nào còn đặt, lấy danh sách gửi xe nghen.',
        'Mở màn hình liệt kê phiên đỗ xe cho mình đọc thông tin từng lượt nha.',
        'Phần tài khoản đỗ xe có các lần đặt nào rồi, đưa ra đây cho mình nhìn.',
        'Lấy các bản ghi gửi xe của tôi ra xem, cứ giữ nguyên tình trạng hiện tại.',
        'Bạn tra hộ danh sách những phiên đỗ xe thuộc tài khoản mình với.',
        'Danh sách lượt giữ chỗ ở bãi đâu rồi, cho mình xem lại trước khi quyết định.',
        'Tui cần tổng quan các lượt đậu xe đã lưu, chưa nhờ đóng hay đặt thêm lượt nào.',
        'Coi giùm trong ứng dụng đỗ xe mình đã có những phiên gửi xe nào nghen.',
        'Đưa toàn bộ lượt gửi xe đang lưu ra cho mình so thông tin một chút.',
        'Mình muốn biết tình trạng các lần đăng ký bãi, mở danh sách các phiên lên giúp.',
        'Nhờ bạn lấy bảng danh sách lượt đỗ xe, mình muốn tự xem lại từng lượt.',
    ],
    'stocks.get_portfolio': [
        'Mình muốn kiểm lại cổ phiếu thuộc tài khoản này, lấy danh mục cùng số lượng đang giữ nhé.',
        'Cho tui nhìn tổng quan các mã cổ phiếu mình sở hữu hiện tại nghen.',
        'Ờ, tài khoản chứng khoán đang nắm những mã nào, mỗi mã bao nhiêu cổ phiếu vậy.',
        'Lấy phần danh mục đầu tư ra để mình xem số lượng cổ phiếu từng mã nha.',
        'Bạn đọc giúp các khoản cổ phiếu hiện có trong tài khoản, mình chỉ xem thôi.',
        'Tui cần đối chiếu phần cổ phiếu đang nắm giữ, mở danh sách đầy đủ cho tui.',
        'Các mã mình mua đang nằm trong danh mục ra sao, lấy thông tin danh mục giùm.',
        'Cho mình xem tài sản cổ phiếu hiện thời, gồm những mã và số lượng đang giữ.',
        'Danh mục chứng khoán của mình hiện có gì, bạn tra ra giúp một lượt nhé.',
        'Mình chưa đặt lệnh gì đâu, chỉ muốn nhìn các cổ phiếu đang sở hữu.',
        'Lấy bảng cổ phiếu nắm giữ để mình kiểm tra số lượng, giữ nguyên tài khoản nha.',
        'Bạn cho biết tình hình danh mục đầu tư hiện có của mình với.',
        'Mình muốn rà lại các vị thế cổ phiếu đang có, hiển thị danh mục giúp.',
        'Tui đang xem tài khoản chứng khoán, lấy phần các mã còn nắm ra coi nghen.',
        'Những cổ phiếu thuộc sở hữu của tôi đang được ghi nhận thế nào, xem danh mục nhé.',
        'Cho mở danh sách khoản nắm giữ chứng khoán, tôi cần kiểm lại từng mã.',
        'Mình muốn xem lại danh mục cổ phiếu trước khi tính chuyện giao dịch, lấy ra giúp nha.',
        'Tài khoản của tui hiện đang giữ số cổ phiếu nào vậy, cho xem danh mục với.',
        'Nhờ lấy phần tổng quan cổ phiếu đang sở hữu, chưa thực hiện lệnh mua bán gì.',
        'Bạn tra danh mục giúp mình, mình cần thấy cả mã lẫn lượng cổ phiếu đang nắm.',
    ],
}
for tool, phrases in forms.items():
    assert len(set(phrases)) >= 20
    path = target / (tool.split('.')[0] + '.yaml')
    bank = json.loads(path.read_text())
    assert not set(phrases) & set(bank['tools'][tool])
    bank['tools'][tool].extend(phrases)
    bank['c52_provenance'] = 'C-authored read-only inventory requests; catalog intent only; no train or test wording copied.'
    path.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + '\n')
print({tool: len(phrases) for tool, phrases in forms.items()})

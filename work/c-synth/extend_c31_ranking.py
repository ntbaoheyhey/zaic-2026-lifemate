"""Original C event ranking wording; no corpus inputs."""
import json
from pathlib import Path

source = Path('work/c-synth/c31-banks')
target = Path('work/c-synth/c31-r02-banks')
target.mkdir(exist_ok=False)
bodies = [
    'Mình cần {q} vé thuộc nhóm {query}. Bỏ {excluded} ra, so giá từng vé ở những chương trình còn đủ vé rồi lấy rẻ nhất; trùng giá thì lấy chương trình còn nhiều vé hơn. Đặt đúng {q} vé, không có nơi đáp ứng thì thôi.',
    'Trong nhóm {query}, đừng chọn {excluded} nha. Chỉ xét nơi còn ít nhất {q} vé, ưu tiên giá vé thấp nhất rồi mới xét lượng vé còn để chọn nơi nhiều nhất. Đặt {q} vé ở nơi thắng, không có thì dừng.',
    'Giúp mình mua {q} vé cho {query}: loại {excluded} trước, loại cả những chương trình thiếu vé. Phần còn lại lấy vé rẻ nhất, giá bằng nhau thì lấy chương trình còn nhiều vé nhất; hết lựa chọn thì khỏi mua.',
    'Ờ, với {query} mình muốn {q} vé, né {excluded} nhé. Chương trình đủ vé nào có đơn giá thấp nhất thì đặt; nếu mấy nơi cùng rẻ nhất, lấy nơi còn nhiều vé nhất. Không nơi nào đủ thì để vậy.',
    'Mua giùm {q} vé trong nhóm {query}, riêng {excluded} bỏ qua. Giá một vé là ưu tiên đầu sau khi lọc đủ vé, số vé còn nhiều nhất chỉ dùng khi giá hòa nhau. Không có phương án đạt thì không đặt.',
    'Cho mình {q} vé của một chương trình {query} nha, không lấy {excluded}. Chọn trong các nơi đủ vé theo giá mỗi vé tăng dần; ở mức giá thấp nhất thì lấy nơi nhiều vé còn nhất. Không còn nơi hợp lệ thì thôi.',
    'À, chốt {q} vé cho nhóm {query}, trừ {excluded}. Đừng chọn nơi thiếu vé; giữa những nơi đủ, mua ở giá vé thấp nhất, nếu bằng giá thì nơi còn nhiều vé nhất được ưu tiên. Thiếu lựa chọn thì dừng.',
    'Đặt {q} vé giùm mình nhé, thuộc nhóm {query} và bỏ {excluded}. So đơn giá giữa các chương trình còn đủ vé, lấy mức thấp nhất; nếu hòa thì so số vé còn và lấy nhiều nhất. Không đủ điều kiện thì khỏi đặt.',
    'Mình muốn đi {query}, lấy {q} vé cùng một chương trình. {excluded} không tính nha; chọn nơi đủ vé có giá từng vé rẻ nhất, đồng giá thì chọn nơi còn nhiều vé nhất. Không có thì đừng đặt.',
    'Dùm mình chọn {query} theo thứ tự này: bỏ {excluded}, giữ các nơi đủ {q} vé, lấy giá vé rẻ nhất, rồi nếu hòa giá mới chọn số vé còn nhiều nhất. Mua {q} vé ở kết quả đó, không có kết quả thì thôi.',
    'Vé {query} thì mình mua {q} cái nha. Không mua {excluded}, cũng không mua chỗ thiếu vé; chọn đơn giá thấp nhất ở chỗ còn đủ, bằng giá thì chọn chỗ còn nhiều vé nhất. Không chọn được thì giữ nguyên.',
    'Nhờ đặt {q} vé cho {query}; mình loại riêng {excluded}. Điều kiện đầu là còn đủ vé, tiếp đó chọn giá mỗi vé thấp nhất, cuối cùng nếu bằng giá chọn chương trình có nhiều vé còn nhất. Không đạt thì thôi nghen.',
    'Chọn giúp một chương trình {query} cho {q} vé, đừng lấy {excluded}. Trong những chương trình đủ vé, nơi nào rẻ nhất mỗi vé thì đặt; ngang giá lấy nơi còn nhiều vé nhất. Hổng có nơi nào thì khỏi đặt.',
    'Ưu tiên rẻ giúp mình khi đặt {q} vé {query}, nhưng bỏ {excluded} và mọi nơi thiếu vé trước nhé. Trong các nơi bằng mức giá thấp nhất, chọn nơi còn nhiều vé nhất; không có ứng viên thì đừng đặt.',
    'Mình lấy {q} vé thuộc {query}; {excluded} thì không. Hãy lọc còn đủ vé rồi chọn giá mỗi vé rẻ nhất, dùng số vé còn nhiều nhất để phân xử nếu đồng giá. Đặt theo lựa chọn đó, không đạt thì dừng nha.',
    'Nghen, mua {q} vé cho chương trình {query}. Bỏ qua {excluded}; trong số đủ vé thì rẻ nhất mỗi vé được chọn, còn nếu giá như nhau thì nhiều vé còn nhất được chọn. Chẳng có lựa chọn thì thôi.',
    'Với {query}, nhờ bạn đặt {q} vé ở chương trình đủ vé có đơn giá thấp nhất sau khi bỏ {excluded}. Nếu nhiều chương trình cùng mức giá đó thì lấy nơi có lượng vé còn lớn nhất. Không tìm được thì đừng mua.',
    'Tui cần {q} vé {query}, loại {excluded} nghen. Lấy nơi đủ vé mà mỗi vé rẻ nhất; trường hợp cùng rẻ nhất mới chọn nơi nhiều vé còn nhất. Đặt {q} vé theo cách đó, không nơi nào đủ thì thôi.',
    'Tính chuyện mua {q} vé {query} giùm mình: không xét {excluded}, không xét chương trình thiếu vé. Chọn đơn giá rẻ nhất trong phần còn lại, đồng giá thì chọn lượng vé còn cao nhất; chọn được mới mua.',
    'Đặt giúp {q} vé trong các chương trình {query}, miễn là đủ vé và không phải {excluded}. Sau hai điều kiện đó chọn giá một vé thấp nhất; giá hòa nhau thì ưu tiên nơi còn nhiều vé nhất. Không có thì bỏ qua nha.',
]
assert len(bodies) == len(set(bodies)) == 20
for path in source.glob('*.yaml'):
    bank = json.loads(path.read_text())
    if path.stem == 'event_tickets':
        config = bank['tied_choice']
        config['unknown'].extend('Tra các chương trình trước nha. ' + body for body in bodies)
        config['known'].extend('Lấy thông tin ở danh sách vừa tra nhé. ' + body for body in bodies)
        config['logic_words'].extend(['đồng giá', 'đơn giá', 'hòa', 'miễn', 'phân xử', 'ưu tiên', 'thiếu', 'né', 'tăng dần', 'lớn nhất', 'cao nhất'])
    bank['c31_retry_provenance'] = 'C-authored shorter event ranking requests; preserve the original solver and duplicate rule.'
    (target / path.name).write_text(json.dumps(bank, ensure_ascii=False, indent=2) + '\n')
print('40 additional original event-ranking phrasings')

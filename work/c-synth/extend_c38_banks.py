"""Author optional serving requests from recipe-tool semantics only."""
import json
from pathlib import Path

source = Path('work/c-synth/c37-banks')
target = Path('work/c-synth/c38-banks')
target.mkdir(exist_ok=False)
config = {
    'original': [
        'Ờ, tìm các công thức dùng {query}, cứ để lượng nguyên liệu như bản gốc nha.',
        'Cho mình xem món có {query}, giữ số khẩu phần vốn có của từng công thức.',
        'À, tra công thức với {query} giùm, chưa cần tính lại lượng nguyên liệu.',
        'Tui muốn xem cách nấu với {query}, để nguyên khẩu phần ban đầu nghen.',
        'Kiếm công thức có {query} dùm tôi, đừng đổi lượng nguyên liệu nhé.',
        'Xem các món dùng {query}, mình muốn đọc đúng định lượng gốc.',
        'Nhờ bạn tìm món với {query}, giữ nguyên số người của công thức.',
        'Tra những công thức có {query} nha, chưa cần quy đổi khẩu phần.',
        'Mình đang tìm món dùng {query}, cứ cho xem bản gốc của từng món.',
        'Ờm, tìm giúp công thức {query}, để nguyên định lượng đang ghi.',
        'Coi các món có {query} giùm, mình hổng cần chỉnh số phần ăn.',
        'Bạn tìm công thức dùng {query}, giữ lượng nguyên liệu ban đầu cho mình.',
        'Dùm mình xem món nào có {query}, khẩu phần cứ theo công thức gốc.',
        'Cho tôi tra món từ {query}, chưa thay đổi số suất ăn nhé.',
        'À đúng, mình cần công thức dùng {query} theo định lượng nguyên bản.',
        'Tìm món có {query} nghen, đừng tính lại lượng cho số người khác.',
        'Nhờ tìm công thức {query}, số khẩu phần giữ y như đang ghi.',
        'Mở danh sách món với {query}, cho xem lượng nguyên liệu gốc nha.',
        'Tui xem thử công thức {query}, cứ giữ nguyên số phần đã có.',
        'Tra các món có {query} giúp mình, chưa chốt số người nên để bản gốc.',
    ],
    'scaled': [
        'Ờ, tìm công thức dùng {query}, tính lượng nguyên liệu cho {servings} người nha.',
        'Cho mình xem món có {query}, quy đổi từng công thức thành {servings} khẩu phần.',
        'À, tra công thức với {query} giùm, chỉnh định lượng đủ {servings} người ăn.',
        'Tui muốn xem các món dùng {query} với lượng nguyên liệu cho {servings} người nghen.',
        'Kiếm công thức có {query} dùm tôi, tính lại cho {servings} suất ăn nhé.',
        'Xem các món dùng {query}, mình cần định lượng của {servings} khẩu phần.',
        'Nhờ bạn tìm món với {query} rồi quy lượng nguyên liệu về {servings} phần ăn.',
        'Tra các công thức có {query}, lần này tính đủ {servings} người nha.',
        'Mình tìm món dùng {query}, mỗi công thức bạn đổi sang {servings} suất giúp.',
        'Ờm, tìm công thức {query} và tính nguyên liệu cho {servings} người ăn.',
        'Coi món nào có {query} giùm, chỉnh số phần ăn thành {servings} nghen.',
        'Bạn tìm công thức dùng {query}, cho mình lượng nguyên liệu của {servings} phần.',
        'Dùm mình xem các món có {query} với định lượng đủ {servings} suất.',
        'Cho tôi tra món từ {query}, quy đổi sang {servings} khẩu phần nhé.',
        'À đúng, mình cần công thức có {query} tính cho {servings} người.',
        'Tìm món có {query} nghen, tính lại nguyên liệu theo {servings} phần ăn.',
        'Nhờ tìm công thức {query}, đổi định lượng của từng món thành {servings} suất.',
        'Mở danh sách món với {query}, cho xem nguyên liệu cần cho {servings} người nha.',
        'Tui muốn coi công thức {query} cho {servings} người, tính lượng tương ứng giùm.',
        'Tra các món có {query} giúp mình, lần này có {servings} người nên quy đổi cho đủ.',
    ],
    'logic_words': ['tìm','tra','xem','coi','kiếm','nguyên','liệu','định','lượng','khẩu','phần','người','suất','ăn','gốc','giữ','để','chưa','đừng','không','hổng','tính','lại','đổi','quy','thành','từng','cho','đủ'],
}
for path in source.glob('*.yaml'):
    bank = json.loads(path.read_text())
    if path.stem == 'recipes':
        bank['recipe_servings'] = config
        bank['c38_provenance'] = 'C authored forty original-versus-scaled recipe requests; catalog/runtime and invented fixtures only.'
    text = json.dumps(bank, ensure_ascii=False, indent=2) + '\n'
    (target / path.name).write_text(text)
    (Path('work/c-synth/banks') / path.name).write_text(text)
print('Wrote 11 banks with 40 new recipe-serving phrasings')

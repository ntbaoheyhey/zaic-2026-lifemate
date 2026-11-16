"""C-authored spoken translation commands and invented multilingual fixtures."""
import json
from pathlib import Path

source = Path('work/c-synth/c33-banks')
target = Path('work/c-synth/c34-banks')
target.mkdir(exist_ok=False)
config = {
    'names': {'vi': 'Việt', 'en': 'Anh', 'ja': 'Nhật', 'ko': 'Hàn', 'zh': 'Trung', 'fr': 'Pháp'},
    'auto': [
        'Ờ, dịch câu “{text}” sang tiếng {target_language} giùm mình nha.',
        'Cho mình bản tiếng {target_language} của câu “{text}” nhé.',
        'Câu “{text}” nói bằng tiếng {target_language} thế nào, dịch dùm.',
        'À, chuyển “{text}” qua tiếng {target_language} cho tôi.',
        'Mình cần dịch đoạn này sang tiếng {target_language}: “{text}”.',
        'Nhờ bạn dịch “{text}” ra tiếng {target_language} nghen.',
        'Tui muốn bản dịch tiếng {target_language} cho câu “{text}”.',
        'Dịch giúp mình câu này qua tiếng {target_language} nha: “{text}”.',
        'Câu cần dịch là “{text}”, ngôn ngữ đích chọn tiếng {target_language}.',
        'Giùm mình chuyển câu “{text}” thành tiếng {target_language} với.',
        'Ờm, lấy bản tiếng {target_language} của “{text}” cho mình.',
        'Bạn dịch qua tiếng {target_language} giúp câu “{text}” được chứ.',
        'Tôi đang cần câu “{text}” ở dạng tiếng {target_language}, dịch hộ nhé.',
        'Dùng chức năng dịch để chuyển “{text}” sang tiếng {target_language}.',
        'Làm ơn dịch câu “{text}” ra tiếng {target_language} cho tui nghen.',
        'À đúng, câu này dịch sang tiếng {target_language}: “{text}”.',
        'Mình chọn tiếng {target_language} làm tiếng đích cho câu “{text}”.',
        'Nhờ chuyển ngữ “{text}” sang tiếng {target_language} nha bạn.',
        'Dùm tôi dịch lời này thành tiếng {target_language}: “{text}”.',
        'Câu “{text}” ấy, mình cần bản dịch tiếng {target_language} ngay nhé.',
    ],
    'explicit': [
        'Ờ, dịch câu tiếng {source_language} “{text}” sang tiếng {target_language} giùm nha.',
        'Cho mình dịch từ tiếng {source_language} qua tiếng {target_language} câu “{text}”.',
        'Câu gốc là tiếng {source_language}: “{text}”. Dịch ra tiếng {target_language} nhé.',
        'À, lấy tiếng {source_language} làm nguồn, tiếng {target_language} làm đích cho “{text}”.',
        'Mình cần chuyển câu “{text}” từ tiếng {source_language} sang tiếng {target_language}.',
        'Nhờ dịch “{text}”, nguồn tiếng {source_language}, đích tiếng {target_language} nghen.',
        'Tui có câu tiếng {source_language} “{text}”, chuyển sang tiếng {target_language} dùm.',
        'Dịch giúp từ tiếng {source_language} sang tiếng {target_language} nha: “{text}”.',
        'Ngôn ngữ gốc là tiếng {source_language}, dịch câu “{text}” thành tiếng {target_language}.',
        'Giùm mình đổi câu tiếng {source_language} “{text}” qua tiếng {target_language} với.',
        'Ờm, câu “{text}” bằng tiếng {source_language}, lấy bản tiếng {target_language} nhé.',
        'Bạn chọn tiếng {source_language} ở đầu vào và tiếng {target_language} ở đầu ra, dịch “{text}”.',
        'Tôi muốn bản tiếng {target_language} của câu tiếng {source_language} “{text}”.',
        'Dùng trình dịch từ tiếng {source_language} qua tiếng {target_language} cho “{text}”.',
        'Làm ơn chuyển câu “{text}” từ tiếng {source_language} ra tiếng {target_language} nghen.',
        'À đúng rồi, dịch tiếng {source_language} sang tiếng {target_language}, câu là “{text}”.',
        'Mình chọn nguồn tiếng {source_language} và đích tiếng {target_language} để dịch “{text}”.',
        'Nhờ chuyển ngữ câu tiếng {source_language} “{text}” sang tiếng {target_language} nha.',
        'Dùm tôi dịch lời này từ tiếng {source_language} thành tiếng {target_language}: “{text}”.',
        'Câu gốc tiếng {source_language} “{text}” ấy, cho tui bản tiếng {target_language} nhé.',
    ],
    'logic_words': ['dịch', 'chuyển', 'ngữ', 'ngôn ngữ', 'sang', 'qua', 'ra', 'thành', 'từ', 'nguồn', 'đích', 'gốc', 'tiếng', 'đầu vào', 'đầu ra'],
    'examples': [],
}
for n in range(2, 21):
    config['examples'] += [
        {'vi': f'Tôi cần {n} chiếc ghế.', 'en': f'I need {n} chairs.', 'ja': f'椅子が{n}脚必要です。', 'ko': f'의자가 {n}개 필요해요.', 'zh': f'我需要{n}把椅子。', 'fr': f"J’ai besoin de {n} chaises."},
        {'vi': f'Tôi có {n} quyển vở.', 'en': f'I have {n} notebooks.', 'ja': f'ノートを{n}冊持っています。', 'ko': f'공책이 {n}권 있어요.', 'zh': f'我有{n}本笔记本。', 'fr': f"J’ai {n} cahiers."},
        {'vi': f'Tôi muốn mua {n} vé.', 'en': f'I would like to buy {n} tickets.', 'ja': f'チケットを{n}枚買いたいです。', 'ko': f'표를 {n}장 사고 싶어요.', 'zh': f'我想买{n}张票。', 'fr': f'Je voudrais acheter {n} billets.'},
    ]
config['examples'] += [
    {'vi': 'Xin chờ một chút.', 'en': 'Please wait a moment.', 'ja': '少し待ってください。', 'ko': '잠시 기다려 주세요.', 'zh': '请稍等一下。', 'fr': 'Veuillez patienter un instant.'},
    {'vi': 'Hẹn gặp lại ngày mai.', 'en': 'See you tomorrow.', 'ja': 'また明日。', 'ko': '내일 만나요.', 'zh': '明天见。', 'fr': 'À demain.'},
    {'vi': 'Đây là vé của tôi.', 'en': 'This is my ticket.', 'ja': 'これは私のチケットです。', 'ko': '이것은 제 표예요.', 'zh': '这是我的票。', 'fr': 'Voici mon billet.'},
    {'vi': 'Tôi sẽ đến vào buổi sáng.', 'en': 'I will arrive in the morning.', 'ja': '朝に到着します。', 'ko': '아침에 도착할 거예요.', 'zh': '我会在早上到达。', 'fr': 'J’arriverai le matin.'},
    {'vi': 'Cửa hàng đã đóng cửa.', 'en': 'The shop is closed.', 'ja': '店は閉まっています。', 'ko': '가게가 문을 닫았어요.', 'zh': '商店已经关门了。', 'fr': 'Le magasin est fermé.'},
    {'vi': 'Bạn có thể giúp tôi không?', 'en': 'Can you help me?', 'ja': '手伝ってもらえますか。', 'ko': '저를 도와주실 수 있나요?', 'zh': '你能帮我吗？', 'fr': 'Pouvez-vous m’aider ?'},
    {'vi': 'Tôi để túi ở trên bàn.', 'en': 'I left the bag on the table.', 'ja': 'かばんをテーブルの上に置きました。', 'ko': '가방을 탁자 위에 두었어요.', 'zh': '我把包放在桌子上了。', 'fr': 'J’ai laissé le sac sur la table.'},
    {'vi': 'Chúng tôi đang chờ xe buýt.', 'en': 'We are waiting for the bus.', 'ja': '私たちはバスを待っています。', 'ko': '우리는 버스를 기다리고 있어요.', 'zh': '我们正在等公交车。', 'fr': 'Nous attendons le bus.'},
]
for path in source.glob('*.yaml'):
    bank = json.loads(path.read_text())
    if path.stem == 'translator':
        bank['translation_languages'] = config
    content = json.dumps(bank, ensure_ascii=False, indent=2) + '\n'
    (target/path.name).write_text(content)
    (Path('work/c-synth/banks')/path.name).write_text(content)
print('11 bank snapshots;40 original language-slot forms;65 invented multilingual literals.')

"""Authored spoken status conditions; no change to typed goals or labels."""
import copy
import json
from pathlib import Path

source = Path('work/c-synth/c39-banks')
destination = Path('work/c-synth/c42-banks')
destination.mkdir(exist_ok=False)

bodies = [
    'Mình đổi kế hoạch rồi, nhưng khoan đụng {entity}. Chỉ {action} nếu trạng thái ghi là {condition}; không đúng thì để yên.',
    'Về {entity} nhé: trạng thái phải là {condition} mới làm việc này giúp mình: {action}. Khác tình trạng ấy thì thôi.',
    'Ờ, có một điều mình cần bạn nhớ: {action} với {entity} khi nó ở trạng thái {condition}, còn trường hợp khác thì khỏi.',
    'Mình đồng ý cho bạn {action}, với điều kiện {entity} được báo là {condition}. Điều kiện sai thì không đổi gì nha.',
    'Nếu dòng trạng thái của {entity} là {condition}, mình nhờ bạn {action}. Còn trạng thái khác thì giữ như cũ giùm.',
    'Nhờ xử lý {entity} theo tình trạng nhé: {condition} thì {action}; không thuộc tình trạng ấy thì không thao tác.',
    'Nè, đừng làm ngay bất kể tình trạng nghen. {Entity} chỉ được {action} khi đang là {condition}; còn lại mình để nguyên.',
    'Chuyện {entity} mình quyết vậy nè: nếu thấy trạng thái {condition} thì {action}, không thì thôi, khỏi đổi chi cả.',
    'Mình muốn {action}, nhưng nhớ xét {entity} trước: phải đúng tình trạng {condition} mới thực hiện giúp nha.',
    'Chỉ một trường hợp mình muốn tác động tới {entity}: lúc trạng thái là {condition}. Khi đó hãy {action}, ngoài ra cứ để vậy.',
    'Ờ, làm theo điều kiện mình nói nghen: {entity} có tình trạng {condition} thì bạn {action}, còn không đúng thì bỏ qua việc này.',
    'Đối với {entity}, mình không nhờ đổi mọi tình trạng đâu. Hễ trạng thái là {condition} thì {action}, khác vậy đừng sửa gì.',
    'Bạn giúp mình {action} cho {entity} nếu tình trạng của nó ghi {condition}. Chưa đúng điều kiện đó thì không làm nha.',
    'Tui chỉ cho phép {action} lúc {entity} mang trạng thái {condition} thôi nghen. Hổng phải vậy thì để nó y như cũ.',
    'Mình nhờ một việc có điều kiện: {action}. Nhưng chỉ áp dụng cho {entity} khi trạng thái là {condition}, còn lại không động tới.',
    'Với {entity}, trạng thái {condition} là điều kiện bắt buộc nha. Đạt điều kiện thì {action}; không đạt thì thôi hết.',
    'À, nếu thông tin cho biết {entity} đang {condition}, bạn {action} dùm. Bất kỳ tình trạng nào khác thì cứ giữ nguyên.',
    'Nhớ giới hạn giúp mình nghen: {action} đối với {entity} chỉ khi tình trạng là {condition}. Không đúng như rứa thì thôi.',
    'Mình chốt cách xử lý rồi: {entity} mà trạng thái {condition} thì {action}, còn nếu mang trạng thái khác thì không thay đổi.',
    'Điều mình muốn là {action} cho {entity}, nhưng bạn chỉ thực hiện khi dòng tình trạng nói {condition}. Còn khác thì dừng ở đó.',
]
known = [
    'Dùng phần tình trạng bạn đã trả lời ở trên nha. ',
    'Thông tin vừa tra vẫn là căn cứ của mình nhé. ',
    'Căn cứ vào bảng trạng thái đã có trong cuộc nói chuyện nhé. ',
    'Bạn đã đưa kết quả rồi, mình quyết định theo thông tin đó. ',
]
unknown = [
    'Trước hết mở danh sách để xem tình trạng hiện giờ giúp mình. ',
    'Bạn tra trạng thái cho mình rồi mới quyết định thao tác nha. ',
    'Mình chưa xem tình trạng, nhờ bạn kiểm tra trong ứng dụng trước. ',
    'Lấy thông tin hiện tại ra xem đã, rồi làm theo lời mình nhé. ',
]
variants = {
    ('train_bus_tickets', 'cancel'): (
        'vé tàu xe duy nhất mình đã đặt', 'đã xác nhận', 'hủy vé đó',
    ),
    ('parking', 'end_session'): (
        'lượt gửi xe duy nhất của mình', 'đang đặt chỗ', 'kết thúc lượt gửi xe đó',
    ),
    ('ecommerce', 'cancel_order'): (
        'đơn đặt mua {item}', 'chờ xử lý hoặc đang giao', 'hủy đơn đó',
    ),
    ('ecommerce', 'request_return'): (
        'đơn đặt mua {item}', 'đã giao', 'yêu cầu trả đơn đó vì {reason}',
    ),
}
summary = []
for path in source.glob('*.yaml'):
    app = path.stem
    bank = copy.deepcopy(json.loads(path.read_text()))
    for (target_app, mode), (entity, condition, action) in variants.items():
        if app != target_app:
            continue
        config = bank['status_guard'][mode]
        for view, prefixes in [('known', known), ('unknown', unknown)]:
            additions = [
                prefixes[i % len(prefixes)] + text.format(
                    entity=entity, Entity=entity[0].upper()+entity[1:],
                    condition=condition, action=action,
                )
                for i, text in enumerate(bodies)
            ]
            assert len(additions) == len(set(additions)) == 20
            assert not set(additions) & set(config[view])
            config[view] += additions
            summary.append({'app':app,'mode':mode,'view':view,'added':20,'total':len(config[view])})
        # Preserve status connectives and the conditional instruction in noisy views.
        config['logic_words'] = sorted(set(config['logic_words']) | {
            'khoan','đụng','động','sửa','bất','kỳ','bắt','buộc','đạt','dòng',
            'trường','hợp','căn','cứ','giới','hạn','tác','động','quyết','định',
            'hễ','nhưng','rứa','chỉ','phép','trả','yên','cũ','ấy','đó',
        })
    (destination/path.name).write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'status':'WRITTEN','rows':summary},ensure_ascii=False))

import json
from pathlib import Path
source=Path('work/c-synth/c24-banks');target=Path('work/c-synth/c25-banks');target.mkdir(exist_ok=False)
forms=[
 '{basis} Với {subject}, nếu {condition} thì {action}, còn lại cứ giữ nguyên nha.',
 '{basis} {subject_cap} mà {condition} thì {action} giùm mình; không phải vậy thì thôi.',
 '{basis} Mình chỉ nhờ {action} đối với {subject} khi {condition}, ngoài trường hợp đó đừng làm gì nhé.',
 '{basis} Nếu {subject} có {condition} thì {action}; hổng đúng thì để nguyên nghen.',
 '{basis} Coi điều kiện này nha: {subject} phải có {condition} rồi mới {action}. Không đạt thì thôi.',
 '{basis} {subject_cap}: chỉ khi {condition} mới {action} giúp mình, chứ trạng thái khác thì giữ nguyên.',
 '{basis} Hễ {subject} có {condition} thì {action} nha; còn không thì khỏi làm.',
 '{basis} Kiểm tra giúp điều này: nếu {condition} ở {subject} thì {action}, không thì đừng thay đổi gì.',
 '{basis} Mình muốn {action} cho {subject}, nhưng chỉ khi {condition}; không đúng thì thôi nghen.',
 '{basis} Đối với {subject}, {condition} thì {action} giùm; trường hợp khác bỏ qua nha.',
 '{basis} {subject_cap} phải có {condition} mới được {action}, còn lại để nguyên giúp mình.',
 '{basis} Mình nhờ {action} với {subject} nếu {condition}; hổng phải trạng thái ấy thì đừng làm.',
 '{basis} Nhớ xem đúng điều kiện nha: {subject} có {condition} thì {action}, ngoài ra không thao tác thêm.',
 '{basis} Nếu đúng {condition} cho {subject}, bạn {action} giúp nhé. Không đúng thì giữ nguyên.',
 '{basis} {action_cap} cho {subject} nếu {condition}, nhưng trạng thái khác thì thôi nha.',
 '{basis} Chỉ {action} với {subject} trong trường hợp {condition}, không phải vậy thì bỏ qua giùm.',
 '{basis} Ờ, {subject} mà có {condition} thì mình nhờ {action}, còn không thì thôi hết nha.',
 '{basis} Với {subject} mình chốt thế này: {condition} thì {action}; mọi trường hợp khác giữ nguyên.',
 '{basis} Làm giùm khi đúng điều kiện thôi nhé: {subject} có {condition} thì {action}, sai điều kiện thì dừng.',
 '{basis} À, {action} cho {subject} nếu {condition} nghen. Không đạt điều đó thì để nguyên.',
]
settings={
 'ecommerce':{
  'cancel_order':('đơn có {item}','trạng thái chờ xử lý hoặc đang giao','hủy đơn đó','Xem tình trạng các đơn mua sắm giúp mình.'),
  'request_return':('đơn có {item}','trạng thái đã giao','yêu cầu trả đơn đó vì {reason}','Cho mình xem trạng thái các đơn mua hàng.'),
 },
 'parking':{'end_session':('lượt đỗ xe duy nhất của mình','trạng thái đang đặt chỗ','kết thúc lượt đỗ đó','Liệt kê các lượt đỗ xe hiện có cho mình.')},
 'train_bus_tickets':{'cancel':('vé tàu xe duy nhất mình đang có','trạng thái đã xác nhận','hủy vé đó','Xem danh sách vé tàu xe của mình nhé.')},
}
unknown=['Xem tình trạng hiện tại trước giúp mình.','Tra tình trạng rồi hãy làm nha.','Ờ, kiểm tra trạng thái hiện giờ giùm.','Xem danh sách hiện tại trước nhé.']
known=['Theo đúng thông tin vừa xem nhé.','Dựa vào kết quả vừa hiện nha.','Ờ, dùng tình trạng vừa tra được nghen.','Lấy thông tin trong kết quả vừa rồi nhé.']
logic='trạng thái chờ xử lý hoặc đang giao đã đặt chỗ xác nhận kết thúc hủy yêu cầu trả đơn vé lượt đỗ duy nhất mình có nếu khi chỉ thì không hổng đúng sai ngoài mọi trường hợp khác còn lại giữ nguyên dừng thôi bỏ qua làm thao tác chưa phải hiện tại vừa xem tra kết quả trước giúp'.split()
for path in source.glob('*.yaml'):
 bank=json.loads(path.read_text())
 if path.stem in settings:
  bank['status_guard']={}
  for mode,(subject,condition,action,history) in settings[path.stem].items():
   node={'history_request':history,'logic_words':logic}
   for label,bases in [('known',known),('unknown',unknown)]:
    node[label]=[form.format(basis=bases[i%len(bases)],subject=subject,subject_cap=subject[0].upper()+subject[1:],condition=condition,action=action,action_cap=action[0].upper()+action[1:]) for i,form in enumerate(forms)]
   bank['status_guard'][mode]=node
  bank['c25_provenance']='C-authored state-dependent action wording; runtime status semantics and U2 invented fixtures only.'
 (target/path.name).write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
print('Authored20 known+20 unknown forms for each of4 status actions')

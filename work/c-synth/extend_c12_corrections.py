"""C-authored current-turn rejection of a previously discussed quantity."""
import json
from pathlib import Path
units={'grocery':'hộp','parking':'giờ','pantry':'gói','train_bus_tickets':'ghế','ecommerce':'cái','event_tickets':'vé','stocks':'cổ phiếu'}
phrases=[
'Không phải {old_q} {unit} hồi nãy đâu, mình đổi lại rồi. {request}',
'Mình sửa chỗ {old_q} {unit} lúc nãy nhé, lấy {new_q} {unit} thôi. {request}',
'Số mình nói trước là {old_q} {unit}, nhưng bây giờ chốt {new_q} {unit}. {request}',
'Khoan lấy theo {old_q} {unit} nha, mình muốn {new_q} {unit} cơ. {request}',
'À, hồi nãy mình nhầm {old_q} {unit}; đúng ý mình là {new_q} {unit}. {request}',
'Tui chốt lại {new_q} {unit}, hổng phải {old_q} {unit} nữa nghen. {request}',
'Bỏ con số {old_q} {unit} mình vừa cân nhắc nhé. {request}',
'Mình đã tính lại rồi, đổi {old_q} {unit} thành {new_q} {unit}. {request}',
'Đừng theo mức {old_q} {unit} cũ, yêu cầu mới là thế này. {request}',
'Từ ý định {old_q} {unit}, mình sửa xuống {new_q} {unit} nha. {request}',
'Ờ, nghe lại giúp mình: {new_q} {unit}, chứ không phải {old_q} {unit}. {request}',
'Con số cuối cùng là {new_q} {unit}; phần {old_q} {unit} mình nói lúc trước bỏ đi. {request}',
'Mình nói rõ lại cho khỏi nhầm nha, không lấy {old_q} {unit}. {request}',
'Chốt theo {new_q} {unit} giùm, mình thôi chọn {old_q} {unit} rồi. {request}',
'Cái mức {old_q} {unit} hồi nãy chỉ là dự tính, giờ mình đổi ý. {request}',
'Mình giảm từ {old_q} {unit} xuống {new_q} {unit}, làm theo yêu cầu mới nhé. {request}',
'Nhớ sửa ý mình vừa nói nha: thay {old_q} {unit} bằng {new_q} {unit}. {request}',
'{old_q} {unit} là con số cũ rồi, mình chọn lại {new_q} {unit} đó. {request}',
'Mình thống nhất {new_q} {unit}, còn {old_q} {unit} thì không chọn nữa. {request}',
'À, để mình chốt lần cuối: bỏ mức {old_q} {unit}, lấy {new_q} {unit} nha. {request}',
]
for app,unit in units.items():
 p=Path('work/c-synth/banks')/(app+'.yaml')
 b=json.loads(p.read_text())
 b['quantity_corrections']=phrases
 b['quantity_unit']=unit
 b['correction_logic_words']=['không','phải','lại','ý','cũ','mới','sửa','nhầm','thay','mà','đừng','bỏ','chốt','đúng','quay','về','tăng','giảm','xuống','thành','bằng','chứ','chọn','thôi','lấy']
 b['c12_provenance']='Independently authored explicit rejected/current quantity phrasing; prior proposal is unexecuted; no corpus input.'
 p.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n')
print('Added 20 correction templates to seven quantity-bearing app banks')

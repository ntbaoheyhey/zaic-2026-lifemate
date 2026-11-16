import json, fcntl
from pathlib import Path
from datetime import datetime
import sys
sys.path.insert(0,'src')
from lifemate.run_io import atomic_json, atomic_bytes
now=datetime.now().astimezone().isoformat(timespec='seconds')
main=json.loads(Path('outputs/v10-d/main-gold-diagnosis.json').read_text())
groups=json.loads(Path('outputs/v10-d/main-gold-groups.json').read_text())
finding={'id':'D-018','time':now,'claim':'Main gold152:115mẫu sai,wrongtool42,argument32,extra18,incomplete10,falseempty7,missingread5,ask1. Sửa riêng3nhóm lớn nhất cho +2.730263/+11.162281/+5.778509đ; độc lập, không cộng. Tổng nhãn lỗi BESTgold/mainGold/fastHeldout=364.','evidence':{'files':['outputs/v10-d/main-gold-diagnosis.json','outputs/v10-d/main-gold-groups.json','research/lifemate/d3-labels.jsonl'],'command':'.venv-full/bin/python scripts/diagnostic_groups_v10.py --root "$LIFEMATE_DATA_ROOT" --diagnosis outputs/v10-d/main-gold-diagnosis.json --output outputs/v10-d/main-gold-groups-RECHECK.json'},'status':'confirmed'}
p=Path('research/lifemate/D-FINDINGS.jsonl')
if not any(json.loads(x)['id']==finding['id'] for x in p.read_text().splitlines()):
 with p.open('a') as f:f.write(json.dumps(finding,ensure_ascii=False)+'\n')
p=Path('research/lifemate/d3-error-taxonomy.md');s=p.read_text().replace('main gold đang chạy','main gold đã đủ152').replace('D-004–D-014','D-004–D-018')
start=s.index('| Nhóm theo luật gốc |');end=s.index('\n**Kiểm tay30:**',start)
rows=[('Sai tên tool','wrong_tool'),('Sai argument','wrong_argument'),('Thừa call','extra_calls'),('Empty sai','false_empty'),('Thiếu call đọc','missing_read'),('Ý định/chưa hoàn tất','intent_or_incomplete'),('Cần hỏi lại','needs_clarification'),('Đúng hoàn toàn','correct')]
ds=[json.loads(Path(f'outputs/v10-d/{n}-diagnosis.json').read_text()) for n in ['best-gold','main-gold','heldout-e5']]
table='| Nhóm theo luật gốc | BEST gold /152 | Main gold /152 | Fast FT heldout /150 |\n|---|---:|---:|---:|\n'
for label,key in rows:
 cells=[f"{d['groups'][key]['samples']} ({d['groups'][key]['percent']:.2f}%)".replace('.',',') for d in ds]
 table+='| '+label+' | '+' | '.join(cells)+' |\n'
s=s[:start]+table+s[end:]
marker='\n## Empty: điều gì đã chứng minh'
extra='\n## Main gold: ba nhóm lớn nhất cũng có phản chứng\n\nMain có115/152 mẫu chưa đạt điểm1; giảm empty không đủ làm tăng tổng điểm. Nhãn chi tiết364 lỗi đã gồm BESTgold119, mainGold115 và fastHeldout130. Bảng main dùng cùng luật tự động; độ chính xác kiểm tay83,33% chỉ áp dụng mẫu BEST đã kiểm.\n\n| Nhóm | Số mẫu | Can thiệp riêng nhóm: tăng điểm | CI95 | Trần thay cả trajectory bằng gold |\n|---|---:|---:|---|---:|\n'
for label,key in rows[:3]:
 g=groups['groups'][key];b=main['groups'][key];ci=g['pair']['ci95']
 extra+=f"| {label} | {g['group_samples']} | +{g['pair']['delta_points']:.6f} | [{ci[0]:.6f}; {ci[1]:.6f}] | +{b['gold_replacement_upper_bound_points']:.6f} |\n"
extra+='\nNguồn D-018, `outputs/v10-d/main-gold-groups.json`; cùng định nghĩa can thiệp và bootstrap1000 seed2026 như BEST. Sai-tool gồm nhiều lỗi cấu trúc, nên đổi tên theo vị trí chỉ thu lại2,73đ so với26,81đ nếu thay cả quỹ đạo. Không coi26,81đ là hiệu quả có thể đạt chỉ bằng chọn tool.\n'
if '## Main gold:' not in s:s=s.replace(marker,extra+marker)
s=s.replace('Control main gold152 đang chạy','Control main gold152 đã hoàn tất')
atomic_bytes(p,s.encode())
p=Path('research/lifemate/D-NOW.md');s=p.read_text();s=s.replace(s.splitlines()[0],f'# D-NOW — v10 ACTIVE {now}')
s=s.replace('- Bước kế tiếp: khi L nhả lock, chạy main oracle names+sequence và initial-empty recheck; thêm main Macaudio để tách ASR cùng nền.','- Bước kế tiếp: sau L H1audio, claim Mac chạy empty-recheck rồi oracle names/sequence từng chunk≤45m; cuối cùng main Macaudio.')
s=s.replace('- D3 draft d3-error-taxonomy.md;249nhãn lỗi BEST+heldout local d3-labels.jsonl, chờ main; D5 H1retrieval/H2empty preregistered.','- D3 đủ364nhãn lỗi/3arms; main wrongtool42/argument32/extra18; oracle nhóm+2.73/+11.16/+5.78; D-018.')
s=s.replace('- Oracle/recheck scripts đã685unittest+Ruff PASS; cần wrapper auto nhả lock khi jobxong.','- Oracle/recheck scripts đã685unittest+Ruff PASS; supervisor local đã có, cần chia chunk≤45m trước chạy.')
atomic_bytes(p,s.encode())
with Path('outputs/handoff/research-v10.json.lock').open('a') as f:
 fcntl.flock(f,fcntl.LOCK_EX);p=Path('outputs/handoff/research-v10.json');d=json.loads(p.read_text())
 d['D'].update(updated_at=now,step='D3 main gold taxonomy and group counterfactuals complete',next='After L H1audio: initial-empty ablation, oracle chunks, main Macaudio',next_mac_request='After L H1audio D claims empty+names+sequence in <=45min chunks; release <=2h. MainMacAudio next separate claim.',main_group_probes={k:{'samples':v['group_samples'],'delta':v['pair']['delta_points'],'ci95':v['pair']['ci95']} for k,v in groups['groups'].items()})
 atomic_json(p,d)
print('D-018, D3, D-NOW and handoff updated; lines',len(s.splitlines()))

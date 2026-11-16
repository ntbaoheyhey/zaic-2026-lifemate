import json, sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,'src')
from lifemate.run_io import atomic_json
base=Path('outputs/v10-d')
r=json.loads((base/'main-oracle-sequence-paired-03.json').read_text())
d=json.loads((base/'main-oracle-sequence-diagnosis-03.json').read_text())
now=datetime.now().astimezone().isoformat(timespec='seconds')
f=Path('research/lifemate/D-FINDINGS.jsonl')
assert not any(json.loads(line)['id']=='D-025' for line in f.read_text().splitlines())
record={'id':'D-025','time':now,'claim':'Main gold oracle sequence đạt47.872807 vs31.469298,delta16.403509 CI95[9.203125,23.435764];42win11loss99tie,104/152exact sequence,9falseempty,8timeout60s;0execution/schema/hasherror.146parse-repair turns,36maxsteps. Biết tên/thứ tự/sốcall chưa bảo đảm thực thi đủ: schema/reference/repeat checks và budget vẫn giữ. Names lọc schema, sequence giữ catalog đầy đủ nên không diễn giải chênh hai arm là riêng tác dụng thứ tự. Không là trần chuỗi hoàn hảo hay phương pháp triển khai.', 'evidence':{'files':['outputs/v10-d/main-oracle-sequence-paired-03.json','outputs/v10-d/main-oracle-sequence-diagnosis-03.json','outputs/v10-d/main-oracle-sequence-03.run.json'],'command':'.venv-full/bin/python outputs/v10-d/summarize_oracle_pair.local.py sequence --output outputs/v10-d/main-oracle-sequence-paired-RECHECK.json','implementation':'scripts/diagnostic_oracles_v10.py:OracleBackend.complete; full catalog for sequence, filtered catalog for names'},'status':'confirmed'}
with f.open('a') as out: out.write(json.dumps(record,ensure_ascii=False)+'\n')
with Path('research/lifemate/experiments-d.jsonl').open('a') as out:
 out.write(json.dumps({'id':'main-oracle-sequence-paired-03','time':now,'session':'D','platform':'CPU','result':'outputs/v10-d/main-oracle-sequence-paired-03.json'},ensure_ascii=False)+'\n')
h=Path('outputs/handoff/research-v10.json');data=json.loads(h.read_text())
data['D'].update(updated_at=now,step='D2 oracle sequence complete; main audio part1 running',next='Finish main audio152, same-platform paired audit, finalize D6 and pause D schedule',sequence_oracle=r)
atomic_json(h,data)
p=Path('research/lifemate/D-NOW.md')
lines=p.read_text().splitlines()
lines[0]='# D-NOW — v10 ACTIVE '+now
for i,line in enumerate(lines):
 if line.startswith('- D0/D1'): lines[i]='- D0/D1/D3/D4/D5 hoàn tất; D2 đủ8bậc, còn mainMacAudio để tách ASR cùngnền; D6 chờ.'
 if line.startswith('- Bước kế tiếp:'): lines[i]='- Bước kế tiếp: chờ mainaudio4×38 trong plan04; ghép152/chấm cặp; chốt D6, pause lịchD, chờ người dùng.'
 if line.startswith('- Plan '): lines[i]='- Plan outputs/v10-d/final-measurements-plan-04.json; status d10-final-measurements-04.status.json; main-audio-part1-01.'
 if line.startswith('- D6 draft'): lines[i]='- D6 draft deep-research-v10.md≤5trang; Lfinal đã ghép; chỉ chờ mainMacAudio trước khi pause lịchD.'
 if line.startswith('- Handoff '): lines[i]='- Handoff outputs/handoff/research-v10.json; findingsD-000..025; output local, không commit labels/predictions.'
 if line.startswith('- Mainaudio preflight'): lines[i]='- Mainaudio preflight01 PASS19coreSHA,4×38khôngtrùng; plan04 đang chạy; không launch plan01 trùng.'
lines.insert(7,'- Sequence COMPLETE47.872807,+16.403509 CI[9.203125,23.435764];104/152exact,8timeout60s; chưa là oracle hoàn hảo. D-025.')
assert len(lines)<=30
p.with_suffix('.md.tmp').write_text('\n'.join(lines)+'\n');p.with_suffix('.md.tmp').replace(p)
print('Recorded D-025, handoff and D-NOW',len(lines),'lines')

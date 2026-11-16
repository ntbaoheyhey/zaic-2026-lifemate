import json,sys
from pathlib import Path
from collections import Counter
from datetime import datetime
sys.path.insert(0,'src')
from lifemate.run_io import atomic_json,atomic_bytes
report={}
for name,groups,diagnosis in [('main-gold','main-gold-groups','main-gold'),('main-audio','main-audio-groups','main-audio'),('fast-heldout','heldout-groups','heldout-e5')]:
 g=json.loads(Path(f'outputs/v10-d/{groups}.json').read_text());d=json.loads(Path(f'outputs/v10-d/{diagnosis}-diagnosis.json').read_text())
 traces={r['id']:r for r in map(json.loads,Path(d['predictions']).with_suffix('.traces.jsonl').read_text().splitlines())}
 false=[r for r in g['zero_calls'] if r['false_empty']]
 items=[]
 for r in false:
  t=traces[r['id']];events=[e for e in t['trace'] if 'model_output' in e]
  items.append({'id':r['id'],'raw_outputs':[e['model_output'] for e in events],'generated_tokens':[e.get('generated_tokens') for e in events],'finish_reasons':[e.get('finish_reason') for e in events],'stop_reason':t['stop_reason']})
 report[name]={'false_empty':len(false),'all_raw_empty':sum(all(x=='' for x in r['raw_outputs']) for r in items),'token_counts':dict(Counter(str(r['generated_tokens']) for r in items)),'source':d['predictions'],'details':items}
atomic_json('outputs/v10-d/empty-token-audit-01.json',report)
now=datetime.now().astimezone().isoformat(timespec='seconds')
finding={'id':'D-019','time':now,'claim':'Main gold7/7, main audio8/8 và fast heldout44/44 false-empty đều decoded text="" và stop. Không phải model trả lời xác nhận bằng văn bản. Main gold tất cả dừng sau1generated token; chưa chứng minh nguyên nhân nằm ở loss/template thay vì prompt.','evidence':{'file':'outputs/v10-d/empty-token-audit-01.json','command':'.venv-full/bin/python outputs/v10-d/audit_empty_tokens.local.py (fresh output name for recheck)'},'status':'confirmed'}
p=Path('research/lifemate/D-FINDINGS.jsonl')
assert not any(json.loads(l)['id']==finding['id'] for l in p.read_text().splitlines())
p.open('a').write(json.dumps(finding,ensure_ascii=False)+'\n')
p=Path('research/lifemate/d3-error-taxonomy.md');s=p.read_text().replace('D-004–D-018','D-004–D-019')
s=s.replace('- Template base/main', '- Audit chi tiết D-019: mainGold7/7, mainAudio8/8 và fastHeldout44/44 false-empty có decoded output rỗng hoàn toàn; mainGold dừng sau1token. Với các FT này, “final_text” là tên nhánh controller, không có nghĩa model đã trả một câu văn. Bằng chứng `empty-token-audit-01.json`; không suy rằng chuỗi trắng là argument hay tool-call bị parse mất.\n- Template base/main')
atomic_bytes(p,s.encode())
p=Path('research/lifemate/D-NOW.md');s=p.read_text().replace(s.splitlines()[0],f'# D-NOW — v10 ACTIVE {now}');s+='- D-019: FT falseempty đều decodedrỗng (mainGold7/mainAudio8/fast44), không phải câu xác nhận; H2 giữEOS/template.\n';atomic_bytes(p,s.encode())
for k,v in report.items():print(k,{a:b for a,b in v.items() if a not in ['details','source']})

import hashlib,json,os,subprocess,sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
parts=[Path('work/c-synth/c24-pilot-wording/sources.jsonl'),Path('work/c-synth/c24-main/sources.jsonl')]
rows=[json.loads(line) for path in parts for line in path.read_text().splitlines()]
assert len(rows)==2400 and len({r['id'] for r in rows})==2400
out=Path('work/c-synth/c24-combined.jsonl');out.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
sha=hashlib.sha256(out.read_bytes()).hexdigest()
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
receipt={'time':now,'sources':len(rows),'sha256':sha,'parts':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in parts},'families':dict(Counter(r['meta']['family'] for r in rows)),'apps':dict(Counter(r['meta']['app'] for r in rows))}
out.with_suffix('.json').write_text(json.dumps(receipt,indent=2)+'\n')
p=Path('outputs/handoff/v22/C/c13-c24-plan.json');d=json.loads(p.read_text());d.update(status='STAGING2400',input=str(out),input_sha256=sha);p.write_text(json.dumps(d,indent=2)+'\n')
subprocess.run([sys.executable,'scripts/c_synth_intake.py','stage','--batch','c24','--input',str(out),'--sha256',sha,'--jobs','2'],check=True)

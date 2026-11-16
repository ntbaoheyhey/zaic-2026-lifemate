import json,sys,hashlib
from pathlib import Path
sys.path.insert(0,'src');sys.path.insert(0,'scripts')
from lifemate.run_io import atomic_json
from diagnose_v10 import selected
mode=sys.argv[1];version=sys.argv[2] if len(sys.argv)>2 else '02';assert mode in ['names','sequence']
base=Path('outputs/v10-d');parts=[base/f'main-oracle-{mode}-part{i+1}-{version}.jsonl' for i in range(4)]
runs=[json.loads(p.with_suffix('.run.json').read_text()) for p in parts]
assert all(r['status']=='complete' and r['oracle']==mode for r in runs)
assert len({r['script_sha256'] for r in runs})==1
expected=[r['id'] for r in selected(Path('../../../Downloads/train+public_test'),'dev-A')]
output=base/f'main-oracle-{mode}-{version}.jsonl'
for suffix in ['.jsonl','.traces.jsonl']:
 rows=[json.loads(line) for p in parts for line in p.with_suffix(suffix).read_text().splitlines()]
 assert [r['id'] for r in rows]==expected
 with output.with_suffix(suffix).open('x') as f:
  for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
atomic_json(output.with_suffix('.run.json'),{'status':'complete','oracle':mode,'samples':152,'parts':[str(p) for p in parts],'part_hashes':[hashlib.sha256(p.read_bytes()).hexdigest() for p in parts],'script_sha256':runs[0]['script_sha256'],'chunk_note':'4chunks of38; same model/config; no repeated samples; load time and cache reset excluded from latency claims.'})
print('Merged',mode,len(expected))

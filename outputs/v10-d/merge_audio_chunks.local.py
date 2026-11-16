import json,sys,hashlib
from pathlib import Path
sys.path.insert(0,'src');sys.path.insert(0,'scripts')
from lifemate.run_io import atomic_json
from diagnose_v10 import selected
base=Path('outputs/v10-d');parts=[base/f'main-audio-part{i+1}-01.jsonl' for i in range(4)]
runs=[json.loads(p.with_suffix('.run.json').read_text()) for p in parts]
assert all(r['status']=='complete' for r in runs)
configs=[{k:v for k,v in r['config'].items() if k not in ['manifest','output']} for r in runs]
assert all(c==configs[0] for c in configs)
assert all(r['source_sha256']==runs[0]['source_sha256'] for r in runs)
expected=[r['id'] for r in selected(Path('../../../Downloads/train+public_test'),'dev-A')]
output=base/'main-audio152-01.jsonl'
for suffix in ['.jsonl','.traces.jsonl']:
 rows=[json.loads(line) for p in parts for line in p.with_suffix(suffix).read_text().splitlines()]
 assert [r['id'] for r in rows]==expected
 with output.with_suffix(suffix).open('x') as f:
  for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
run={'status':'complete','mode':'aggregate_of_disjoint_chunks','source_sha256':runs[0]['source_sha256'],'models':runs[0]['models'],'samples':152,'config':{**runs[0]['config'],'manifest':'outputs/dev-ab.json','output':str(output)},'parts':[str(p) for p in parts],'part_hashes':[hashlib.sha256(p.read_bytes()).hexdigest() for p in parts],'chunk_note':'Four disjoint38 chunks; same sources/model/controller; no partial dataset score. Per-part provenance in referenced run files; no aggregate model-load or single-process latency claim.'}
atomic_json(output.with_suffix('.run.json'),run)
print('Merged main audio',len(expected))

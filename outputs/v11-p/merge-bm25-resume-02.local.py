import hashlib,json,sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path[:0]=['src','scripts']
from lifemate.run_io import atomic_json
from lifemate.data import select_rows
plan_path=Path('outputs/v11-p/bm25-audio-resume-plan-02.json');plan=json.loads(plan_path.read_text())
parts=[Path(plan['prefix']),Path(plan['remaining'])];output=Path(plan['aggregate'])
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
runs=[json.loads(p.with_suffix('.run.json').read_text()) for p in parts]
assert [r['status'] for r in runs]==['complete','complete'] and [r['samples'] for r in runs]==[118,34]
configs=[{k:v for k,v in r['config'].items() if k not in ['manifest','output']} for r in runs]
assert configs[0]==configs[1]
assert runs[0]['models']==runs[1]['models'] and runs[0]['source_sha256']==runs[1]['source_sha256']
assert runs[0]['dataset_sha256']==runs[1]['dataset_sha256']
assert len({datetime.fromisoformat(r['created_at']).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date() for r in runs})==1
expected=[r['id'] for r in select_rows(Path('../../../Downloads/train+public_test'),'train','outputs/dev-ab.json','dev-A')]
outputs={}
for suffix in ['.jsonl','.traces.jsonl']:
 chunks=[p.with_suffix(suffix).read_bytes() for p in parts]
 ids=[json.loads(line)['id'] for chunk in chunks for line in chunk.splitlines()]
 assert ids==expected and len(set(ids))==152 and all(chunk.endswith(b'\n') for chunk in chunks)
 outputs[output.with_suffix(suffix)]=b''.join(chunks)
asr={}
for part in parts:
 mapping=json.loads(part.with_suffix('.asr.json').read_text())
 for key,value in mapping.items():
  assert key not in asr or asr[key]==value
  asr[key]=value
meta={'status':'complete','mode':'aggregate_of_disjoint_chunks','source_sha256':runs[0]['source_sha256'],'models':runs[0]['models'],'samples':152,'config':{**runs[0]['config'],'manifest':'outputs/dev-ab.json','output':str(output)},'dataset_sha256':runs[0]['dataset_sha256'],'manifest_sha256':sha('outputs/dev-ab.json'),'selection_sha256':hashlib.sha256('\n'.join(expected).encode()).hexdigest(),'parts':[str(p) for p in parts],'part_hashes':[sha(p) for p in parts],'part_run_sha256':[sha(p.with_suffix('.run.json')) for p in parts],'part_trace_sha256':[sha(p.with_suffix('.traces.jsonl')) for p in parts],'script_sha256':sha(__file__),'chunk_note':'Verified paired118 prefix from user-interrupted run plus34 fresh samples, disjoint complete same-day; identical config/source/model. No partial score or single-process latency claim.'}
all_paths=[*outputs,output.with_suffix('.asr.json'),output.with_suffix('.run.json')]
assert not any(p.exists() for p in all_paths)
for p,payload in outputs.items():p.write_bytes(payload)
atomic_json(output.with_suffix('.asr.json'),asr);atomic_json(output.with_suffix('.run.json'),meta)
print(json.dumps({'output':str(output),'samples':152,'parts':[118,34],'asr_keys':len(asr)}))

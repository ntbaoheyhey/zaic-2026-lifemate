"""Compare uncensored replay state while preserving the frozen R3 proxy gate."""
import collections,copy,json
from pathlib import Path
from lifemate.data import load_runtime,read_jsonl
from lifemate.run_io import timestamp,atomic_json
from r11_rationalize import digest

def differences(a,b,path=()):
 if type(a) is not type(b):
  return [(path,a,b)]
 if isinstance(a,dict):
  out=[]
  for k in a.keys()|b.keys():
   out.extend(differences(a.get(k),b.get(k),(*path,k)))
  return out
 if isinstance(a,list):
  if len(a)!=len(b):return [(path,a,b)]
  return [x for i,(u,v) in enumerate(zip(a,b)) for x in differences(u,v,(*path,str(i)))]
 return [] if a==b else [(path,a,b)]

root=Path('data')
runtime=load_runtime(root,'train')
from zaic_tools.utils import FREE_TEXT_KEYS
raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl')}
details=[]
counts=collections.Counter()
hashes={str(p):digest(p) for p in [Path('data/train/zaic_tools/utils.py'),Path('src/lifemate/evaluate.py'),Path('outputs/v11-r20-free-text-state-full64-02.py')]}
for i in range(4):
 folder=Path(f'outputs/v11-r3-pilot64-part{i}-01')
 path=folder/'stripped-trajectories.jsonl'
 reportpath=folder/'report.json'
 report=json.loads(reportpath.read_text())
 assert digest(path)==report['files_sha256'][str(path)]
 hashes.update({str(p):digest(p) for p in [path,reportpath]})
 for row in read_jsonl(path):
  sid=row['source_id']
  env=runtime.ToolEnv('train',sid,root=root)
  expected=copy.deepcopy(env.get_state())
  expected.update(copy.deepcopy(raw[sid]['label']['final_state']))
  for step in row['steps']:
   result=env.call(step['action']['name'],step['action'].get('arguments',{}))
   assert result==step['result']
  assert env.get_state_hash()==row['replay_hash']==runtime.state_hash(expected)
  diffs=differences(expected,env.get_state())
  exact_calls=[s['action'] for s in row['steps']]==raw[sid]['label']['tool_calls']
  counts['accepted']+=1
  counts['exact_gold_calls']+=exact_calls
  counts['raw_state_differs']+=bool(diffs)
  counts['raw_state_differs_and_only_free_text']+=bool(diffs) and all(any(k in FREE_TEXT_KEYS for k in path) for path,_,_ in diffs)
  details.append({'id':row['id'],'source_id':sid,'exact_gold_calls':exact_calls,'raw_state_differences':[{'path':'.'.join(path),'gold':gold,'actual':actual,'free_text_excluded_from_hash':any(k in FREE_TEXT_KEYS for k in path)} for path,gold,actual in diffs]})
out=Path('outputs/v11-r20-free-text-state-full64-02.json')
assert not out.exists()
atomic_json(out,{'time':timestamp(),'counts':dict(counts),'details':details,'input_sha256':hashes,'scope':'Provided canonical hash strips free-text. Raw differences are not necessarily errors, but omitted semantic qualifiers need review before SFT. No proxy/yield/gate changes.'})
print(json.dumps(dict(counts)))

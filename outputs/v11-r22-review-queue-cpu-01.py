"""Build local review evidence only; never choose semantic decisions automatically."""
import argparse,copy,json
from pathlib import Path
from lifemate.data import read_jsonl,load_runtime,make_input
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest
from r11_curate_rationalization import row_digest
from r11_expansion_protocol import training_ids
from render_fewshot_training import verify_paths
MISSING=object()
def differences(a,b,path=()):
 if a is MISSING or b is MISSING:
  return [{'path':list(path),'gold_present':a is not MISSING,'actual_present':b is not MISSING,'gold':None if a is MISSING else a,'actual':None if b is MISSING else b}]
 if type(a) is not type(b):return [{'path':list(path),'gold':a,'actual':b}]
 if isinstance(a,dict):return [d for k in sorted(a.keys()|b.keys()) for d in differences(a.get(k,MISSING),b.get(k,MISSING),(*path,k))]
 if isinstance(a,list) and len(a)==len(b):return [d for i,(x,y) in enumerate(zip(a,b)) for d in differences(x,y,(*path,i))]
 return [] if a==b else [{'path':list(path),'gold':a,'actual':b}]
parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
assert not args.output.exists() and not args.output.is_absolute() and not args.source.is_absolute()
source=args.source/'stripped-trajectories.jsonl';reportpath=args.source/'report.json';report=json.loads(reportpath.read_text());verify_paths(report['files_sha256']);assert report['files_sha256'][str(source)]==digest(source)
partition_paths=[Path(p) for p in ['outputs/splits.json','outputs/p4-training-partition-01/manifest.json','outputs/v8-r-agent-heldout-150-01/manifest.json']]
parts=[json.loads(p.read_text()) for p in partition_paths];allowed=set(training_ids(*parts));assert digest('data/train/train.jsonl')==parts[0]['dataset_sha256']
raw={r['id']:r for r in read_jsonl('data/train/train.jsonl')};rows=read_jsonl(source);assert len(rows)==report['kept_unique_trajectories']
runtime=load_runtime(Path('data'),'train');from zaic_tools.utils import FREE_TEXT_KEYS
queue=[];exact=0
for row in rows:
 sid=row['source_id'];assert sid in allowed and row['item']==make_input(raw[sid],'train')
 env=runtime.ToolEnv('train',sid,root=Path('data'));expected=copy.deepcopy(env.get_state());expected.update(copy.deepcopy(raw[sid]['label']['final_state']))
 for step in row['steps']:assert env.call(step['action']['name'],step['action'].get('arguments',{}))==step['result']
 calls=[s['action'] for s in row['steps']];assert env.get_tool_calls()==calls and env.get_state_hash()==row['replay_hash']==runtime.state_hash(expected)
 if calls==raw[sid]['label']['tool_calls']:exact+=1;continue
 diff=differences(expected,env.get_state())
 for d in diff:d['free_text_excluded_from_hash']=any(k in FREE_TEXT_KEYS for k in d['path'])
 queue.append({'id':row['id'],'source_id':sid,'row_sha256':row_digest(row),'item':row['item'],'gold_calls':raw[sid]['label']['tool_calls'],'actual_calls':calls,'raw_state_differences':diff,'decision':'pending-explicit-review'})
result={'time':timestamp(),'source':str(source),'accepted':len(rows),'exact_gold_calls':exact,'pending_review':len(queue),'raw_state_differs':sum(bool(r['raw_state_differences']) for r in queue),'queue':queue,'input_sha256':{str(p):digest(p) for p in [source,reportpath,*partition_paths,Path(__file__).relative_to(Path.cwd()),Path('data/train/zaic_tools/utils.py')]},'scope':'Local TRAIN review evidence only;no automatic decisions,no hint or target edits,no remote upload,no model gain.'}
atomic_json(args.output,result);print(json.dumps({k:result[k] for k in ['accepted','exact_gold_calls','pending_review','raw_state_differs']}))

"""Refresh complete-prompt runtime probes after the R4 correctness repair."""
import copy,json
from pathlib import Path
from completion_dataset import RawCompletionDataset
from r11_mlx_backward_probe import read_training_pair
from r11_rationalize import digest
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json,timestamp
from transformers import AutoTokenizer
corpora=[Path('outputs/v11-r5-render-main-e5-01'),Path('outputs/v11-r5-render-r4-grounded-e5-02')]
allrows=[]
for folder in corpora:
 reportpath=folder/'report.json'
 report=json.loads(reportpath.read_text())
 data=folder/'train-ready.jsonl'
 assert report['files_sha256'][str(data)]==digest(data)
 for row in read_jsonl(data):allrows.append((row,data,reportpath))
shortest=min((x for x in allrows if not x[0]['terminal']),key=lambda x:(x[0]['total_tokens'],x[0]['id']))
longest=max(allrows,key=lambda x:(x[0]['total_tokens'],x[0]['id']))
selections=[]
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True,trust_remote_code=False)
for kind,(row,data,reportpath) in [('input',shortest),('max-input',longest)]:
 path=Path(f'outputs/v11-r5-feasibility-grounded-{kind}-02.json')
 assert not path.exists()
 selection={'selection':'shortest complete nonterminal pair' if kind=='input' else 'longest complete pair','dataset':str(data),'report':str(reportpath),'id':row['id'],'source_id':row['source_id'],'total_tokens':row['total_tokens'],'scope':'Training-only deterministic runtime probe,not throughput/quality. Refresh again if R3 data or inference prompt changes.'}
 atomic_json(path,selection)
 _,actual,hashes=read_training_pair(path)
 dataset=RawCompletionDataset([actual],tokenizer,[actual['source_id']],8072)
 dataset.process(actual)
 selections.append({'selection':str(path),'tokens':actual['total_tokens'],'completion_tokens':actual['completion_tokens'],'input_sha256':hashes})
planpath=Path('outputs/v11-r7-launch-plan-03.json')
assert not planpath.exists()
plan=json.loads(Path('outputs/v11-r7-launch-plan-02.json').read_text())
for arm in plan['arms']:
 assert not Path(arm['output']).exists() and not Path(arm['supervisor']).exists()
 if '--whole-training-pair' in arm['command']:
  cmd=arm['command']
  if '--training-pair-selection' in cmd:
   index=cmd.index('--training-pair-selection')
   cmd[index+1]=selections[1]['selection']
  else:cmd+=['--training-pair-selection',selections[0]['selection']]
plan.update(created_at=timestamp(),supersedes='outputs/v11-r7-launch-plan-02.json',cpu2='outputs/v11-r7-grounded-stress-cpu2-02.json',data_note='R4grounded03/E5render02 replaces ungrounded legacy R4. Frozen R3 generation unaffected. No model launched.')
plan['input_sha256']={str(p):digest(p) for p in [Path('scripts/r11_mlx_backward_probe.py'),*[Path(x['selection']) for x in selections]]}
atomic_json(planpath,plan)
out=Path(plan['cpu2']);assert not out.exists()
atomic_json(out,{'time':timestamp(),'pass':True,'probes':selections,'model_loaded':False})
old=Path('outputs/v11-r5-main-h150-launch-plan-01.json')
control=json.loads(old.read_text())
control['time']=timestamp()
control['supersedes']=str(old)
control['input_sha256'].pop('outputs/v11-r5-render-r4-e5-01/train-ready.jsonl')
control['input_sha256']['outputs/v11-r5-render-r4-grounded-e5-02/train-ready.jsonl']=digest('outputs/v11-r5-render-r4-grounded-e5-02/train-ready.jsonl')
hids=set(json.loads(Path('outputs/v8-r-agent-heldout-150-01/manifest.json').read_text())['ids'])
assert len(hids)==150
assert not hids&{r['source_id'] for r,_,_ in allrows}
out=Path('outputs/v11-r5-main-h150-launch-plan-02.json');assert not out.exists()
atomic_json(out,control)
print(json.dumps({'plan':str(planpath),'probes':[{k:x[k] for k in ['selection','tokens','completion_tokens']} for x in selections],'heldout_disjoint':True,'model_loaded':False}))

"""Pin R7 source and stress prompts against the completed curated pilot mix."""
import json
from pathlib import Path
from transformers import AutoTokenizer
from completion_dataset import RawCompletionDataset
from r11_mlx_backward_probe import read_training_pair
from r11_rationalize import digest
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json,timestamp
folder=Path('outputs/v11-r5-mixed-e5-cpu-01');data=folder/'train-ready.jsonl';reportpath=folder/'report.json'
report=json.loads(reportpath.read_text());assert digest(data)==report['files_sha256'][str(data)]
rows=read_jsonl(data)
short=min((r for r in rows if not r['terminal']),key=lambda r:(r['total_tokens'],r['id']))
long=max(rows,key=lambda r:(r['total_tokens'],r['id']))
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True,trust_remote_code=False)
selections=[]
for kind,row in [('input',short),('max-input',long)]:
 out=Path(f'outputs/v11-r5-feasibility-final64-{kind}-03.json');assert not out.exists()
 atomic_json(out,{'selection':'shortest complete nonterminal pair' if kind=='input' else 'longest complete pair','dataset':str(data),'report':str(reportpath),'id':row['id'],'source_id':row['source_id'],'total_tokens':row['total_tokens'],'scope':'Frozen main+groundedR4+reviewedR3 recipe;runtime feasibility only,not quality.'})
 _,actual,hashes=read_training_pair(out);dataset=RawCompletionDataset([actual],tokenizer,[actual['source_id']],8072);dataset.process(actual)
 selections.append(dict(selection=str(out),tokens=actual['total_tokens'],completion_tokens=actual['completion_tokens'],input_sha256=hashes))
plan=json.loads(Path('outputs/v11-r7-launch-plan-03.json').read_text())
for arm in plan['arms']:
 assert not Path(arm['output']).exists() and not Path(arm['supervisor']).exists()
 if '--training-pair-selection' in arm['command']:
  pos=arm['command'].index('--training-pair-selection')+1;arm['command'][pos]=selections[int(arm['stage'].startswith('max-'))]['selection']
 arm['requires']=arm['requires'].replace('3505','2743')
plan.update(created_at=timestamp(),supersedes='outputs/v11-r7-launch-plan-03.json',cpu2='outputs/v11-r7-final64-stress-cpu2-03.json',data_note='All4R3parts complete;semantic reviewed R3 + correctedR4 + main mixed without truncated trajectories;newmodel/runtime/input identity source pinned. No modelprobe yet.',pilot_guard='Require full8068-token finite-gradient adapter-onlyupdate on chosen capacity before R5;shortest2743 is feasibility only.')
plan['input_sha256']={str(p):digest(p) for p in [Path('scripts/r11_mlx_backward_probe.py'),Path('scripts/r11_probe_parity.py'),Path('scripts/r11_rationalize.py'),reportpath,*[Path(r['selection']) for r in selections]]}
out=Path('outputs/v11-r7-launch-plan-04.json');assert not out.exists();atomic_json(out,plan)
out=Path(plan['cpu2']);assert not out.exists();atomic_json(out,{'time':timestamp(),'pass':True,'probes':selections,'model_loaded':False})
control=json.loads(Path('outputs/v11-r5-main-h150-launch-plan-02.json').read_text())
hids=set(json.loads(Path('outputs/v8-r-agent-heldout-150-01/manifest.json').read_text())['ids']);assert len(hids)==150 and not hids&{r['source_id'] for r in rows}
control.update(time=timestamp(),supersedes='outputs/v11-r5-main-h150-launch-plan-02.json');control['input_sha256'][str(data)]=digest(data)
out=Path('outputs/v11-r5-main-h150-launch-plan-03.json');assert not out.exists();atomic_json(out,control)
print({'cpu2':[(r['tokens'],r['completion_tokens']) for r in selections],'heldout150_disjoint':True})

import importlib.util,json,sys
from pathlib import Path
from autopilot_state import now,update_state
from kaggle_claims import edit_claims
from prepare_p2_llm_continuation import digest
spec=importlib.util.spec_from_file_location('cli','outputs/kaggle/v72-b-onboard.local.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
for job,folder in [('v8-r-main-merge-s1-01','merged-llm-fp16'),('v8-r-main-common-s2-01','heldout-result')]:
 root=Path('outputs/kaggle')/job;s=json.loads(Path('outputs/train-state.json').read_text());j=next(x for x in s['kaggle_jobs'] if x['id']==job)
 assert j['status']=='COMPLETE' and j['session']=='R'
 if j.get('results_verified'):print(job,'already verified');continue
 result=root/'results'/folder;run=json.loads((result/'run.json').read_text());assert run['platform']=='kaggle' and run['dtype']=='torch.float16'
 if folder=='merged-llm-fp16':
  source=json.loads((root/'portable/export-code/export-input.json').read_text())
  assert run['status']=='smoke-complete' and run['gpu']==['Tesla T4','Tesla T4']
  assert run['checkpoint']==source['checkpoint']=='checkpoint-000200' and run['training_run_sha256']==source['training_run_sha256']
 else:
  assert run['status']=='complete' and run['smoke'] and run['examples']==2 and run['gpu_names']==['Tesla T4','Tesla T4']
  assert run['input_sha256']==digest(root/'portable/heldout-evaluation/run.json')
  assert run['results'][0]['checkpoint']=='checkpoint-000200'
  assert run['runtime']['packages']['peft']=='0.18.1'
 q=m.cli(j['account'],['quota','--format','json'],root/'quota-after.local.json');assert q.returncode==0
 remaining=float(next(x for x in json.loads(q.stdout) if x['resource']=='GPU')['remaining'].removesuffix('h'));used=round(j['gpu_hours_before']-remaining,2);stamp=now()
 with edit_claims() as doc:
  c=next(c for c in doc['claims'] if c['job']==job and c['session']=='R');assert c['status'] in ['running','done']
  c.update(status='done',completed_at=stamp,gpu_hours_actual=used,quota_hours_remaining=remaining,note='Terminal smoke PASS; checkpoint200 and source hash verified; smoke is not quality evidence.')
 def change(state):
  entry=next(x for x in state['kaggle_jobs'] if x['id']==job)
  entry.update(results_verified=True,results=str(result),verified_at=stamp,gpu_hours_actual=used,quota_hours_remaining=remaining,journaled=True)
  state['updated_at']=stamp
  return state
 update_state('outputs/train-state.json',change)
 f=Path('research/lifemate/experiments-train.jsonl');prior=[json.loads(x) for x in f.read_text().splitlines()]
 assert not any(x.get('id',x.get('run_id'))==job for x in prior)
 entry={'id':job,'at':stamp,'session':'R','status':'COMPLETE','platform':'kaggle','gpu':['Tesla T4','Tesla T4'],'dtype':'torch.float16','checkpoint':'checkpoint-000200','results_verified':True,'run_sha256':digest(result/'run.json'),'gpu_hours_actual':used,'quality_measured':False,'decision':'smoke-pass'}
 with f.open('a') as h:h.write(json.dumps(entry,ensure_ascii=False)+'\n')
 print(json.dumps({'job':job,'account':j['account'],'smoke':'PASS','quota':remaining,'used':used}),flush=True)

import importlib.util,json,sys
from pathlib import Path
from autopilot_state import now,update_state
from cuda_latency import digest
from kaggle_claims import edit_claims
JOB=sys.argv[1];ROOT=Path('outputs/kaggle')/JOB
assert JOB in {'v8-r-asrctx-h350-01','v8-r-fastpair-s2-02','v8-r-fastpair-s2-03','v8-r-fastpair-h150-01'}
s=json.loads(Path('outputs/train-state.json').read_text());j=next(x for x in s['kaggle_jobs'] if x['id']==JOB)
assert not s['user_paused'] and j['session']=='R' and j['status'] in {'COMPLETE','ERROR','CANCELLED'}
if j.get('results_verified'):print('already collected');raise SystemExit(0)
sp=importlib.util.spec_from_file_location('cli','outputs/kaggle/v72-b-onboard.local.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
meta=json.loads((ROOT/'kernel/kernel-metadata.json').read_text());assert meta['is_private'] is True
r=m.cli(j['account'],['kernels','output',meta['id'],'-p',str(ROOT/'results'),'--file-pattern',r'(agent-pair/[^/]+\.(json|jsonl)|asr-context/[^/]+\.(json|jsonl)|inference.log)$','--quiet'],ROOT/'collect.local.log');assert r.returncode==0
result=ROOT/'results'/('agent-pair' if 'fastpair' in JOB else 'asr-context');passed=False
if j['status']=='COMPLETE':
 d=json.loads((result/'run.json').read_text());assert d['status']=='complete' and d['gpu']==['Tesla T4','Tesla T4'] and d['dtype']=='torch.float16'
 assert d['input_manifest_sha256']==digest(ROOT/'payload/research-manifest.json')
 if 'fastpair' in JOB:
  assert d['samples']==j['samples'] and d['smoke']==(j['samples']==2) and d['completed_arms']==['best-e5','fewshot0']
  for name,h in d['artifacts_sha256'].items():assert Path(name).name==name and digest(result/name)==h
  for arm in d['completed_arms']:
   rows=[json.loads(x) for x in (result/(arm+'.jsonl')).read_text().splitlines()];traces=[json.loads(x) for x in (result/(arm+'.traces.jsonl')).read_text().splitlines()]
   assert len(rows)==len(traces)==j['samples']
   if j['samples']==2:assert not any(t.get('execution_error') for t in traces)
 else:
  assert d['samples']==d['completed']==350 and not d['smoke']
  assert d['predictions_sha256']==digest(result/'predictions.jsonl')
 passed=True
q=m.cli(j['account'],['quota','--format','json'],ROOT/'quota-after.local.json');assert not q.returncode
quota=float(next(x for x in json.loads(q.stdout) if x['resource']=='GPU')['remaining'].removesuffix('h'));used=round(j['gpu_hours_before']-quota,2);stamp=now()
with edit_claims() as doc:
 c=next(c for c in doc['claims'] if c['job']==JOB and c['session']=='R');assert c['status']=='running'
 c.update(status='done' if passed else 'failed',completed_at=stamp,gpu_hours_actual=used,quota_hours_remaining=quota,last_remote_status=j['status'],note='Terminal outputs collected; '+('provenance verified; quality decision separate.' if passed else 'preserve failure outputs and investigate before any fresh retry.'))
def update(d):
 e=next(x for x in d['kaggle_jobs'] if x['id']==JOB);e.update(results_verified=passed,results=str(result),collected_at=stamp,gpu_hours_actual=used,quota_hours_remaining=quota)
 d['updated_at']=stamp;return d
update_state('outputs/train-state.json',update)
f=Path('research/lifemate/experiments-train.jsonl');prior=[json.loads(x) for x in f.read_text().splitlines()]
assert not any(x.get('id',x.get('run_id'))==JOB for x in prior),'Update existing row, never duplicate'
entry={'id':JOB,'at':stamp,'session':'R','platform':'kaggle','gpu':['Tesla T4','Tesla T4'],'dtype':'torch.float16','status':'COMPLETE' if passed else j['status'],'partition':j['partition'],'samples':j['samples'],'gpu_hours_actual':used,'quota_precision':.01,'results_verified':passed,'input_manifest_sha256':digest(ROOT/'payload/research-manifest.json'),'quality_decision':'pending-scoring' if passed else 'no-quality-evidence'}
if (result/'run.json').exists():entry['run_sha256']=digest(result/'run.json')
with f.open('a') as h:h.write(json.dumps(entry,ensure_ascii=False)+'\n')
print(json.dumps({'job':JOB,'account':j['account'],'status':j['status'],'verified':passed,'quota':quota,'gpu_hours_used':used}))

"""Collect B8 metadata only, verify the pilot criterion, and release its claim."""
import datetime
import json
from pathlib import Path
from kaggle_common import BUS,authenticate,atomic_json,edit_claims,load,locked,now,sha
from v23_asr_wpl import pilot_verdict

JOB='v23b-wpl-all-pilot-01'
prior_path=BUS/'v23.4-B8-pilot.json'
if prior_path.exists():
 prior=load(prior_path)
 bus=load(BUS/'B2A.json')
 results=[json.loads(line) for line in (BUS/'RESULTS.jsonl').read_text().splitlines()]
 recorded=any(row.get('job')==JOB and row.get('metric')=='pilot_verdict' for row in results)
 published=bus.get('v23_4',{}).get('B8',{}).get('job')==JOB
 if recorded and published:
  assert sha(prior['verdict_path'])==prior['verdict_sha256']
  assert sha(prior['resume_path'])==prior['resume_sha256']
  print(json.dumps({'job':JOB,'status':prior['status'],'value':prior['verdict']['value'],'already_collected':True}))
  raise SystemExit
claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==JOB)
assert claim['session']=='V23B' and claim['account']=='acc20'
dest=Path('outputs/kaggle')/JOB/'collected'
saved=dest/'collection.json'
if not saved.exists():
 api,_=authenticate(claim['account'])
 status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
 if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
  print(json.dumps({'job':JOB,'status':status}));raise SystemExit
 dest.mkdir(parents=True,exist_ok=True)
 pattern=r'^(initial-training[.]log|install[.]log|wpl-provenance[.]json|pilot-verdict[.]json)$|^wpl-initial/(identity|stage-complete|budget-stop|smoke|progress|smoke-transcripts)[.]jsonl?$|^wpl-initial/latest/resume[.]json$'
 cursor=None
 while True:
  files,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(dest),file_pattern=pattern,quiet=True,force=False,page_size=100,page_token=cursor)
  assert not any(Path(f).suffix in {'.safetensors','.pt','.bin'} for f in files)
  if not cursor:break
 q=api.quota_view().gpu_quota
 assert q.time_reserved.total_seconds()==0
 remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
 receipt={'job':JOB,'time':now().isoformat(),'remote_status':status,'gpu_hours_actual':claim['quota_at_claim']-remaining,'quota_remaining_after':remaining,'weights_downloaded':False,'files_sha256':{str(p.relative_to(dest)):sha(p) for p in dest.rglob('*') if p.is_file() and p.name!='collection.json'}}
 atomic_json(saved,receipt)
 with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
  entry=next(c for c in document['claims'] if c['job']==JOB);entry.update(status='done',last_remote_status=status,collected_at=now().isoformat(),gpu_hours_actual=receipt['gpu_hours_actual'],quota_remaining_after=remaining)
receipt=load(saved)
if not (dest/'pilot-verdict.json').exists():
 print(json.dumps({'job':JOB,'status':'COLLECTED_NO_VERDICT_DIAGNOSE','remote_status':receipt['remote_status']}));raise SystemExit(1)
v=load(dest/'pilot-verdict.json');resume=load(dest/'wpl-initial/latest/resume.json');smoke=load(dest/'wpl-initial/smoke.json')
assert v['resume_sha256']==sha(dest/'wpl-initial/latest/resume.json')
assert resume['identity']['candidate']=='W-PL' and resume['identity']['train_clips']==5036
assert resume['identity']['wpl_all_stage']=='initial' and resume['identity']['epochs']==8
assert 'train-state.pt' in resume['files_sha256'] and any(x.endswith('.safetensors') for x in resume['files_sha256'])
progress=[]
for line in (dest/'initial-training.log').read_text().splitlines():
 try: row=json.loads(line)
 except ValueError: continue
 if isinstance(row,dict) and 'loss' in row and 'step' in row:progress.append(row)
local=pilot_verdict(progress,smoke,resume,now=now())
assert all(local[k]==v[k] for k in ['finite_loss','logged_losses','successful_updates','skipped_updates','train_smoke_clips','train_smoke_empty','planned_epochs'])
assert local['value']==v['value'],'ETA changed enough to cross gate; investigate before continuing'
state={'status':'PILOT_PASS_READY_EXACT_CONTINUATION' if v['value']=='pass' else 'PILOT_FAIL_CLOSED','time':now().isoformat(),'job':JOB,'account':claim['account'],'kernel_slug':claim['kernel_slug'],'verdict':v,'verdict_path':str(dest/'pilot-verdict.json'),'verdict_sha256':sha(dest/'pilot-verdict.json'),'resume_path':str(dest/'wpl-initial/latest/resume.json'),'resume_sha256':v['resume_sha256'],'checkpoint_path':v['checkpoint_path'],'gpu_hours_actual':receipt['gpu_hours_actual'],'no_local_weights':True}
atomic_json(BUS/'v23.4-B8-pilot.json',state)
row={'session':'B','time':state['time'],'model':'W-PL','checkpoint':'all-train-pilot-step'+str(v['successful_updates']),'recipe':'Original W-PL all5036;epoch1 of original8epoch schedule;stages2-4 fresh optimizer atLR1e-5;v23.4 pilot','epoch':resume['epoch'],'clips':5036,**v,'evidence':state['verdict_path'],'gpu_hours':receipt['gpu_hours_actual']}
with locked(BUS/'RESULTS.jsonl'):
 p=BUS/'RESULTS.jsonl';rows=[json.loads(x) for x in p.read_text().splitlines()]
 if not any(x.get('job')==JOB and x.get('metric')=='pilot_verdict' for x in rows):
  with p.open('a') as f:f.write(json.dumps(row)+'\n')
with locked(BUS/'B2A.json'):
 p=BUS/'B2A.json';d=load(p);d['v23_4']['B8']=state;d['B8_preparation'].update(status=state['status'],launch_allowed=v['value']=='pass',long_run_allowed=v['value']=='pass',pilot_result=str(BUS/'v23.4-B8-pilot.json'));d['updated']=state['time'];atomic_json(p,d)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines[9]=f"B8 pilot {v['value'].upper()}:finite={v['finite_loss']};20train empty{v['train_smoke_empty']};step{v['successful_updates']};ETA{v['eta']};exact resume saved;acc20 released.";lines[-1]='Updated: '+state['time'];p.write_text('\n'.join(lines)+'\n')
print(json.dumps({'job':JOB,**{k:v[k] for k in ['value','successful_updates','train_smoke_empty','eta','finite_loss']},'gpu_hours':receipt['gpu_hours_actual']}))

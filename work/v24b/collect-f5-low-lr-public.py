"""Collect the complete fixed-F5 low-LR file, preserving the v24 slot/adoption gates."""
import argparse,json
from pathlib import Path
from kaggle_common import BUS,authenticate,atomic_json,edit_claims,load,locked,now,sha,quota_usage
from v22_public import assemble
from v22_results import append_results
from v23_asr_measurements import latency_summary

p=argparse.ArgumentParser();p.add_argument('--job',default='v24b-f5-wpl-low-lr-public-01');a=p.parse_args()
done=BUS/'v24B-low-lr-public.done'
if done.exists():print('LOW_LR_PUBLIC_ALREADY_COLLECTED');raise SystemExit
claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==a.job)
assert claim['session']=='V24B'
out=Path('outputs/kaggle')/a.job/'collected';saved=out/'collection.json'
if not saved.exists():
 api,_=authenticate(claim['account']);status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
 with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
  c=next(c for c in d['claims'] if c['job']==a.job);c.update(last_verified_at=now().isoformat(),last_remote_status=status)
 if status not in ['COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED']:
  print(json.dumps({'job':a.job,'status':status}));raise SystemExit
 out.mkdir(parents=True,exist_ok=True);cursor=None
 while True:
  files,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(out),file_pattern=r'^(p[01]/(public([.](run|traces))?[.]jsonl?|public[.]log|input-provenance[.]json)|install[.]log|wall-result[.]json)$',quiet=True,force=False,page_size=100,page_token=cursor)
  if not cursor:break
 q=api.quota_view().gpu_quota
 remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
 live_claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==a.job)
 receipt={'job':a.job,'time':now().isoformat(),'remote_status':status,**quota_usage(live_claim,remaining),'quota_remaining':remaining,'files_sha256':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}}
 atomic_json(saved,receipt)
 with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
  c=next(c for c in d['claims'] if c['job']==a.job);c.update(status='done' if status=='COMPLETE' else 'failed',collected_at=receipt['time'],gpu_hours_actual=receipt['gpu_hours_actual'],physical_gpu_hours_actual=receipt['physical_gpu_hours_actual'])
receipt=load(saved);assert receipt['remote_status']=='COMPLETE','Diagnose retained shard evidence before retry'
output=Path('outputs/public/v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl')
validation=load(output.with_suffix('.validation.json')) if output.exists() else assemble(Path.home()/'Downloads/train+public_test',[out/'p0',out/'p1'],output)
assert validation['samples']==634 and validation['kit_validation_exit']==0
traces=[json.loads(line) for i in (0,1) for line in (out/f'p{i}/public.traces.jsonl').read_text().splitlines()]
assert len(traces)==634 and all(r['watchdog_seconds']==50 for r in traces)
timing=latency_summary(traces);atomic_json(out/'latency-summary.json',timing)
pre=load(Path('kaggle/jobs')/a.job/'cpu-preflight.json')
record={'session':'B','time':now().isoformat(),'model':'F5-c1646 alpha1 + W-PL lowLR e6','checkpoint':'F5-c1646','metric':'public_file_validated','value':True,'job':a.job,'file':str(output),'sha256':validation['sha256'],'samples':634,'empty':validation['empty'],'baseline_empty':53,'baseline_public':52.35,'watchdog':50,'timeouts':validation['timeouts'],'execution_errors':sum(bool(r.get('execution_error')) for r in traces),'latency':timing,'kit_validation_exit':0,'asr_sha256':pre['asr_sha256'],'parameters_conservative':pre['conservative_total'],'public_score':None,'asr_final_changed':False,'slot_eligible':validation['empty']<=50,'candidate':pre['asr_candidate']}
append_results(BUS/'RESULTS.jsonl',[record])
with locked(BUS/'PUBLIC.md'):
 path=BUS/'PUBLIC.md';s=path.read_text()
 if str(output) not in s:
  s+='\n\n| File | Maker | LLM | ASR | Empty | Timeouts | Public | Evidence |\n|---|---|---|---|---:|---:|---|---|\n| '+str(output)+' | B | F5-c1646 alpha1 | W-PL lowLR e6 | '+str(record['empty'])+' vs53 | '+str(record['timeouts'])+' | pending | '+record['sha256']+' |\n';path.write_text(s)
with locked(BUS/'B2A.json'):
 path=BUS/'B2A.json';d=load(path);d['wpl_low_lr_public']={**record,'status':'READY_ELIGIBLE_FOR_SLOT' if record['slot_eligible'] else 'NO_SLOT_EMPTY_GATE'}
 if record['slot_eligible']:
  if d.get('eval_request'):d.setdefault('eval_request_history',[]).append(d['eval_request'])
  d['eval_request']={'file':str(output),'sha256':record['sha256'],'empty':record['empty'],'eligible':True,'request_slot':True,'reason':'v24-B fixed-F5 ASR change;<=50empty;adopt only same-LLM public>=BEST+0.3;user uploads'}
 d['updated']=record['time'];atomic_json(path,d)
atomic_json(done,record)
print(json.dumps(record))

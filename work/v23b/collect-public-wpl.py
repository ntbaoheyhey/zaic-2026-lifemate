"""Collect both B2 public shards, validate with the kit, and hand off once."""
import json,sys
from pathlib import Path
from kaggle_common import authenticate,load,sha,now,edit_claims,locked,atomic_json,BUS
from v22_public import assemble
from v22_results import append_results
from v23_asr_measurements import latency_summary
JOB=sys.argv[1] if len(sys.argv)>1 else 'v23b-c1178-wpl-public-01'
claims=load('outputs/handoff/kaggle-claims.json')['claims']
matches=[c for c in claims if c['job']==JOB]
if not matches:print('NOT_LAUNCHED');sys.exit(0)
claim=matches[0]
assert claim['session']=='V23B'
candidate=load(BUS/'asr-wpl-inference-candidate.json')
epoch=candidate['epoch']
threshold=round(load(BUS/'B2A.json')['asr_final']['public_score']+0.3,8)
done=BUS/'v23B-B3.done'
if done.exists():
 print(json.dumps({'job':JOB,'status':'ALREADY_READY','record':load(done)}));sys.exit(0)
api,owner=authenticate(claim['account'])
status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
 c=next(c for c in d['claims'] if c['job']==JOB);c.update(last_verified_at=now().isoformat(),last_remote_status=status)
if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
 print(json.dumps({'job':JOB,'status':status}));sys.exit(0)
dest=Path('outputs/kaggle')/JOB/'collected';dest.mkdir(parents=True,exist_ok=True)
pattern=r'^(p[01]/(public([.](run|traces))?[.]jsonl?|public[.]log|input-provenance[.]json)|install[.]log|wall-result[.]json)$'
cursor=None
while True:
 files,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(dest),file_pattern=pattern,quiet=True,force=False,page_size=100,page_token=cursor)
 if not cursor:break
q=api.quota_view().gpu_quota
assert q.time_reserved.total_seconds()==0
remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
actual=claim['quota_at_claim']-remaining
receipt={'job':JOB,'time':now().isoformat(),'remote_status':status,'gpu_hours_actual':actual,'physical_gpu_hours_actual':2*actual,'quota_remaining_after':remaining,'files_sha256':{str(p.relative_to(dest)):sha(p) for p in dest.rglob('*') if p.is_file() and p.name!='collection.json'}}
atomic_json(dest/'collection.json',receipt)
with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
 c=next(c for c in d['claims'] if c['job']==JOB);c.update(status='done',collected_at=now().isoformat(),gpu_hours_actual=actual,physical_gpu_hours_actual=2*actual,quota_remaining_after=remaining)
assert status=='COMPLETE','Diagnose failed shard; preserve all evidence'
output=Path('outputs/public/v23-c2-c1178-alpha1-wpl-public.jsonl')
validation=load(output.with_suffix('.validation.json')) if output.exists() else assemble(Path.home()/'Downloads/train+public_test',[dest/'p0',dest/'p1'],output)
assert validation['samples']==634 and validation['kit_validation_exit']==0
trace_rows=[json.loads(line) for i in range(2) for line in (dest/f'p{i}/public.traces.jsonl').read_text().splitlines()]
asr_times=[r['asr_seconds'] for r in trace_rows if isinstance(r.get('asr_seconds'),(int,float))]
public_asr_mean=sum(asr_times)/len(asr_times) if asr_times else None
assert len(trace_rows)==634
timing=latency_summary(trace_rows)
atomic_json(dest/'latency-summary.json',timing)
stamp=now().isoformat()
row={'session':'B','time':stamp,'model':'C2-c1178 alpha1 + W-PL epoch'+str(epoch),'checkpoint':'C2-c1178','recipe':'Same45.98 LLM and frozen inference source;only ASR W-PM to W-PL;two ordinal shards','epoch':epoch,'metric':'public_file_validated','value':True,'clips':1933,'samples':634,'job':JOB,'file':str(output),'asr':'W-PL','watchdog':50,'empty':validation['empty'],'baseline_empty':65,'timeouts':validation['timeouts'],'sha256':validation['sha256'],'kit_validation_exit':0,'public_score':None,'adoption_threshold':threshold,'t4_asr_seconds_per_sample':candidate['decode_seconds_per_sample_T4'],'public_t4_asr_seconds_per_sample':public_asr_mean,'public_asr_timed_samples':len(asr_times)}
row.update(timing)
append_results(BUS/'RESULTS.jsonl',[row])
with locked(BUS/'PUBLIC.md'):
 p=BUS/'PUBLIC.md';s=p.read_text()
 if str(output) not in s:
  s+='\n| B W-PL epoch'+str(epoch)+' | '+str(output)+' | C2-c1178 alpha1 | 634 | '+str(validation['empty'])+' (vs65/60) | '+str(validation['timeouts'])+' | Pending user score; adopt at'+str(threshold)+'; T4 max '+format(timing['t4_sample_seconds_max'],'.2f')+'s | '+validation['sha256']+' |\n'
  p.write_text(s)
with locked(BUS/'B2A.json'):
 d=load(BUS/'B2A.json');d['asr_wpl_public']={**row,'status':'READY_AWAIT_USER_SCORE'};d['updated']=stamp;atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';s=p.read_text().splitlines();s=[f'B3 READY W-PL e{epoch}: {output};empty{validation["empty"]} vs65;timeouts{validation["timeouts"]};await score;adopt>={threshold}.' if line.startswith('B3 ') else line for line in s];s[-1]='Updated: '+stamp;p.write_text('\n'.join(s)+'\n')
atomic_json(done,row)
print(json.dumps(row))

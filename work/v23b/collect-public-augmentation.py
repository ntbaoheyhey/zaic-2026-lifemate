"""Collect both B2 public shards, validate with the kit, and hand off once."""
import argparse,json,sys
from pathlib import Path
from kaggle_common import authenticate,load,sha,now,edit_claims,locked,atomic_json,BUS
from v22_public import assemble
from v22_results import append_results
from v23_asr_measurements import latency_summary
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('job',nargs='?')
parser.add_argument('--all-train',choices=['plain','augmented','wpl'])
args=parser.parse_args()
if args.all_train:
 train_job=load('outputs/handoff/v22/B2A.json')['asr_wpl_all_candidate']['job'] if args.all_train=='wpl' else ('v23b-asr-all-wpm-aug-01' if args.all_train=='augmented' else 'v23b-asr-all-wpm-01')
 if args.all_train=='wpl': assert train_job in [f'v23b-wpl-all-export-{i:02d}' for i in (1,2,3)]
 default_job='v23b-c1178-wpl-all-public-01' if args.all_train=='wpl' else ('v23b-c1178-wpm-all-aug-public-01' if args.all_train=='augmented' else 'v23b-c1178-wpm-all-public-01')
 candidate_path=BUS/(train_job+'-inference-candidate.json')
 output=Path('outputs/public/v23-c2-c1178-alpha1-wpl-all-public.jsonl') if args.all_train=='wpl' else Path('outputs/public/v23-c2-c1178-alpha1-wpm-all'+('-aug' if args.all_train=='augmented' else '')+'-public.jsonl')
 bus_key='asr_wpl_all_public' if args.all_train=='wpl' else ('asr_aug_public' if args.all_train=='augmented' else 'asr_all_public')
 done=BUS/('v23B-B8.done' if args.all_train=='wpl' else ('B7-all-public-ready.json' if args.all_train=='augmented' else 'v23B-B4.done'))
 label='B8:' if args.all_train=='wpl' else ('B7:' if args.all_train=='augmented' else 'B4:')
 variant='all-clips W-PL' if args.all_train=='wpl' else ('all-clips augmented W-PM' if args.all_train=='augmented' else 'all-clips W-PM')
else:
 default_job='v23b-c1178-wpm-aug-public-01'
 candidate_path=BUS/'asr-wpm-aug-inference-candidate.json'
 output=Path('outputs/public/v23-c2-c1178-alpha1-wpm-aug-public.jsonl')
 bus_key='asr_aug_dev_public';done=BUS/'B7-dev-public-ready.json';label='B7:';variant='augmented W-PM'
JOB=args.job or default_job
claims=load('outputs/handoff/kaggle-claims.json')['claims']
matches=[c for c in claims if c['job']==JOB]
if not matches:print('NOT_LAUNCHED');sys.exit(0)
claim=matches[0]
assert claim['session']=='V23B'
candidate=load(candidate_path)
epoch=candidate['epoch']
threshold=round(load(BUS/'B2A.json')['asr_final']['public_score']+0.3,8)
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
validation=load(output.with_suffix('.validation.json')) if output.exists() else assemble(Path.home()/'Downloads/train+public_test',[dest/'p0',dest/'p1'],output)
assert validation['samples']==634 and validation['kit_validation_exit']==0
trace_rows=[json.loads(line) for i in range(2) for line in (dest/f'p{i}/public.traces.jsonl').read_text().splitlines()]
asr_times=[r['asr_seconds'] for r in trace_rows if isinstance(r.get('asr_seconds'),(int,float))]
public_asr_mean=sum(asr_times)/len(asr_times) if asr_times else None
assert len(trace_rows)==634
timing=latency_summary(trace_rows)
atomic_json(dest/'latency-summary.json',timing)
stamp=now().isoformat()
row={'session':'B','time':stamp,'model':'C2-c1178 alpha1 + '+variant+' epoch'+str(epoch),'checkpoint':'C2-c1178','recipe':'Same45.98 LLM and frozen inference source;only ASR W-PM e4 to '+variant+';two ordinal shards','epoch':epoch,'metric':'public_file_validated','value':True,'clips':1933,'samples':634,'job':JOB,'file':str(output),'asr':candidate['name'],'watchdog':50,'empty':validation['empty'],'baseline_empty':65,'timeouts':validation['timeouts'],'sha256':validation['sha256'],'kit_validation_exit':0,'public_score':None,'adoption_threshold':threshold,'t4_asr_seconds_per_sample':candidate['decode_seconds_per_sample_T4'],'public_t4_asr_seconds_per_sample':public_asr_mean,'public_asr_timed_samples':len(asr_times)}
row.update(timing)
append_results(BUS/'RESULTS.jsonl',[row])
with locked(BUS/'PUBLIC.md'):
 p=BUS/'PUBLIC.md';s=p.read_text()
 if str(output) not in s:
  s+='\n| B '+variant+' epoch'+str(epoch)+' | '+str(output)+' | C2-c1178 alpha1 | 634 | '+str(validation['empty'])+' (vs65/60) | '+str(validation['timeouts'])+' | Pending user score; adopt at'+str(threshold)+'; T4 max '+format(timing['t4_sample_seconds_max'],'.2f')+'s | '+validation['sha256']+' |\n'
  p.write_text(s)
with locked(BUS/'B2A.json'):
 d=load(BUS/'B2A.json');d[bus_key]={**row,'status':'READY_AWAIT_USER_SCORE'};d['updated']=stamp;atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';s=p.read_text().splitlines();s=[f'{label} READY {variant} e{epoch}: {output};empty{validation["empty"]} vs65;timeouts{validation["timeouts"]};await score;adopt>={threshold}.' if (line.startswith(label) or (args.all_train=='wpl' and line.startswith('B8 '))) else line for line in s];s[-1]='Updated: '+stamp;p.write_text('\n'.join(s)+'\n')
atomic_json(done,row)
if args.all_train=='augmented':
 atomic_json(BUS/'v23B-B7.done',row)
 if not (BUS/'v23B-B4.done').exists():atomic_json(BUS/'v23B-B4.done',{**row,'replaced_by':'B7 public-adopted augmentation all-clips recipe'})
print(json.dumps(row))

"""Collect W-PL all-train progress without local model or optimizer tensors."""
import argparse
import json
import re
from pathlib import Path
from kaggle_common import BUS,authenticate,atomic_json,edit_claims,load,locked,now,sha
from v23_asr_wpl_result import completed_selection,inspect_training

p=argparse.ArgumentParser()
p.add_argument('--job',required=True)
a=p.parse_args()
assert re.fullmatch(r'v23b-wpl-all-continue-0[1-3]',a.job)
record_path=BUS/(a.job+'-training.json')
if record_path.exists():
 print(json.dumps({'job':a.job,'status':load(record_path)['status'],'already_collected':True}));raise SystemExit
matches=[c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==a.job]
if not matches:
 print(json.dumps({'job':a.job,'status':'NOT_LAUNCHED'}));raise SystemExit
claim=matches[0]
assert claim['session']=='V23B'
plan=load(Path('kaggle/jobs')/a.job/'cpu-preflight.json')
assert not plan['pilot'] and plan['training_code_identical_to_pilot']
dest=Path('outputs/kaggle')/a.job/'collected'
saved=dest/'collection.json'
if not saved.exists():
 api,_=authenticate(claim['account'])
 status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
 if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
  print(json.dumps({'job':a.job,'status':status}));raise SystemExit
 privacy=load(dest.parent/'launch/privacy.json')
 assert privacy['private'] and privacy['group_editor_verified']
 dest.mkdir(parents=True,exist_ok=True)
 pattern=r'^(initial-training[.]log|continuation-training[.]log|install[.]log|wpl-provenance[.]json|wpl-result[.]json)$|^wpl-(initial|continuation)/(identity|stage-complete|budget-stop|smoke|progress|smoke-transcripts|complete|best|metrics|epoch-[0-9]+-transcripts)[.]jsonl?$|^wpl-(initial|continuation)/(latest|best)/resume[.]json$'
 cursor=None
 while True:
  files,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(dest),file_pattern=pattern,quiet=True,force=False,page_size=100,page_token=cursor)
  assert not any(Path(f).suffix in {'.safetensors','.pt','.bin'} for f in files)
  if not cursor:break
 q=api.quota_view().gpu_quota
 assert q.time_reserved.total_seconds()==0
 remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
 # A quota reset can occur during a long segment; never turn that into negative usage.
 actual=claim['quota_at_claim']-remaining
 receipt={'job':a.job,'time':now().isoformat(),'remote_status':status,'gpu_hours_actual':actual if actual>=0 else None,'usage_crossed_quota_reset':actual<0,'quota_remaining_after':remaining,'weights_downloaded':False,'files_sha256':{str(p.relative_to(dest)):sha(p) for p in dest.rglob('*') if p.is_file() and p.name!='collection.json'}}
 atomic_json(saved,receipt)
 with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
  entry=next(c for c in document['claims'] if c['job']==a.job)
  entry.update(status='done',last_remote_status=status,collected_at=receipt['time'],gpu_hours_actual=receipt['gpu_hours_actual'],quota_remaining_after=remaining)
receipt=load(saved)
assert receipt['remote_status']=='COMPLETE','Diagnose retained logs before a retry'
result=inspect_training(dest,plan)
result.update(job=a.job,account=claim['account'],kernel_slug=claim['kernel_slug'],time=now().isoformat(),collection=str(saved),collection_sha256=sha(saved),gpu_hours_actual=receipt['gpu_hours_actual'],public_audio_used_for_training=False,source_pilot=plan['source_pilot'])
if result['status']=='TRAINING_COMPLETE':
 selected=load(BUS/'asr-final-wpl-epoch4.json')
 selection=completed_selection(dest/'wpl-continuation',selected,plan['clips_sha256'])
 selection_path=dest/'final-selection.json'
 atomic_json(selection_path,selection)
 best=load(dest/'wpl-continuation/best.json')
 result.update(selection_path=str(selection_path),selection_sha256=sha(selection_path),cer=best['cer'],empty=best['empty'],decode_seconds_per_sample_T4=best['decode_seconds_per_sample'],heldout=False,completed_epochs=4)
atomic_json(record_path,result)
with locked(BUS/'RESULTS.jsonl'):
 path=BUS/'RESULTS.jsonl';rows=[json.loads(x) for x in path.read_text().splitlines()]
 if not any(r.get('job')==a.job and r.get('metric')=='all_train_segment' for r in rows):
  row={'session':'B','time':result['time'],'model':'W-PL','checkpoint':'all-train-step'+str(result['step']),'recipe':'Public-winning W-PL all5036 fixed1+3epochs;exact pilot continuation','epoch':result['epoch'],'metric':'all_train_segment','value':result['status'],'job':a.job,'clips':5036,'step':result['step'],'cursor':result['cursor'],'skipped':result['skipped'],'evidence':str(record_path),'gpu_hours':result['gpu_hours_actual']}
  if 'cer' in result:row.update(cer=result['cer'],empty=result['empty'],heldout=False)
  with path.open('a') as f:f.write(json.dumps(row)+'\n')
with locked(BUS/'B2A.json'):
 path=BUS/'B2A.json';d=load(path)
 d['asr_wpl_all_candidate']=result
 d['v23_4']['B8'].update(status=result['status'],latest_training_result=str(record_path),latest_job=a.job)
 d['updated']=result['time'];atomic_json(path,d)
with locked(BUS/'B-NOW.md'):
 path=BUS/'B-NOW.md';lines=path.read_text().splitlines()
 next_step='export+public20 sanity' if result['status']=='TRAINING_COMPLETE' else 'continue exact state'
 lines=[f'B8 {result["status"]}:{a.job};epoch{result["epoch"]}/step{result["step"]}/cursor{result["cursor"]};next {next_step};account released.' if x.startswith('B8 ') else x for x in lines]
 lines[-1]='Updated: '+result['time'];path.write_text('\n'.join(lines)+'\n')
print(json.dumps({k:result[k] for k in ('job','status','epoch','step','cursor','gpu_hours_actual')}))

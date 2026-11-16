"""Deliver C's verified train-only diagnostic once and retain its measured receipt."""
import sys,json
from pathlib import Path
from kaggle_common import authenticate,load,sha,now,BUS,locked,edit_claims,atomic_json
from v22_results import append_results
JOB=sys.argv[1] if len(sys.argv)>1 else 'v23b-c1-fit300-03'
matches=[c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==JOB]
if not matches:print('C1_NOT_LAUNCHED');sys.exit(0)
claim=matches[0];api,owner=authenticate(claim['account'])
status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
 c=next(c for c in d['claims'] if c['job']==JOB);c.update(last_remote_status=status,last_verified_at=now().isoformat())
if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
 print(json.dumps({'job':JOB,'status':status}));sys.exit(0)
dest=Path('outputs/kaggle')/JOB/'collected';dest.mkdir(parents=True,exist_ok=True)
files,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(dest),file_pattern=r'^(receipt[.]json|transcripts[.]jsonl|install[.]log)$',quiet=True,force=False,page_size=100)
assert not cursor
if status!='COMPLETE' or not (dest/'receipt.json').exists():
 with locked(BUS/'B2C.json'):
  d=load(BUS/'B2C.json');d['requests']['C1-fit300'].update(status='FAILED_DIAGNOSE',remote_status=status);atomic_json(BUS/'B2C.json',d)
 raise RuntimeError('C1 run failed; diagnose before retry')
receipt=load(dest/'receipt.json');assert receipt['clips']==300 and receipt['leak_check']=='pass' and receipt['train_only'] and receipt['optimization_steps']==0
assert receipt['transcripts_sha256']==sha(dest/'transcripts.jsonl')
expected={r['clip'] for r in map(json.loads,(BUS/'C/c1-fit300-clips.jsonl').read_text().splitlines())}
rows=[json.loads(s) for s in (dest/'transcripts.jsonl').read_text().splitlines()]
assert len(rows)==300 and {r['clip'] for r in rows}==expected
# C may edit its own analysis; write only the explicitly requested output.
output=BUS/'C/c1-fit300-transcripts.jsonl'
if output.exists():assert sha(output)==receipt['transcripts_sha256']
else:output.write_bytes((dest/'transcripts.jsonl').read_bytes())
receipt_path=BUS/'c1-fit300-B-receipt.json';atomic_json(receipt_path,{**receipt,'job':JOB,'time':now().isoformat(),'output':str(output)})
q=api.quota_view().gpu_quota;assert q.time_reserved.total_seconds()==0
remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600;actual=claim['quota_at_claim']-remaining
with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
 c=next(c for c in d['claims'] if c['job']==JOB);c.update(status='done',collected_at=now().isoformat(),gpu_hours_actual=actual,quota_remaining_after=remaining)
record={'status':'READY','job':JOB,'time':now().isoformat(),'path':str(output),'receipt':str(receipt_path),'clips':300,'cer':receipt['cer'],'empty':receipt['empty'],'leak_check':'pass','sha256':receipt['transcripts_sha256']}
with locked(BUS/'B2C.json'):
 d=load(BUS/'B2C.json');d['requests']['C1-fit300']=record;d['updated']=now().isoformat();atomic_json(BUS/'B2C.json',d)
append_results(BUS/'RESULTS.jsonl',[{'session':'B','time':now().isoformat(),'model':'W-PM','checkpoint':'W-PM-epoch4','recipe':'C1 300 trained-on clips;original ASR_DEV greedy evaluation;no optimization','epoch':4,'metric':'C1_ASR_TRAIN300_CER','value':receipt['cer'],'clips':300,'job':JOB,'empty':receipt['empty'],'transcripts_sha256':receipt['transcripts_sha256']}])
print(json.dumps(record))

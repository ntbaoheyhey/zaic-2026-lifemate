import argparse,json
from pathlib import Path
from kaggle_common import BUS,authenticate,load,atomic_json,locked,edit_claims,now,sha
from v22_results import append_results
p=argparse.ArgumentParser();p.add_argument('--job',required=True);a=p.parse_args();job=a.job
claims=load('outputs/handoff/kaggle-claims.json')['claims'];c=next(x for x in claims if x['job']==job)
assert c['session']=='V23B' and job.startswith('v23b-wpl-oom-parity-')
api,_=authenticate(c['account']);status=str(api.kernels_status(c['kernel_slug']).status).split('.')[-1]
with edit_claims(handoff=str(BUS/'B-NOW.md')) as doc:
    entry=next(x for x in doc['claims'] if x['job']==job);entry.update(last_verified_at=now().isoformat(),last_remote_status=status)
if status not in ['COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED']:
    print(json.dumps({'job':job,'status':status}));raise SystemExit
out=Path('outputs/kaggle')/job/'collected';out.mkdir(parents=True,exist_ok=True)
if not (out/'collection.json').exists():
    pattern=r'^(complete[.]json|panel[.]json|install[.]log|(baseline|fixed)/panel[.](jsonl|traces[.]jsonl|run[.]json|summary[.]json|log))$'
    cursor=None
    while True:
        files,cursor=api.kernels_output(c['kernel_slug']+'/1',str(out),file_pattern=pattern,quiet=True,force=False,page_size=100,page_token=cursor)
        if not cursor:break
    q=api.quota_view().gpu_quota;assert q.time_reserved.total_seconds()==0
    remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
    rec={'job':job,'status':status,'time':now().isoformat(),'gpu_hours_actual':c['quota_at_claim']-remaining,'physical_gpu_hours_actual':2*(c['quota_at_claim']-remaining),'quota_remaining':remaining,'files_sha256':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}}
    atomic_json(out/'collection.json',rec)
else:rec=load(out/'collection.json')
with edit_claims(handoff=str(BUS/'B-NOW.md')) as doc:
    entry=next(x for x in doc['claims'] if x['job']==job);entry.update(status='done',collected_at=rec['time'],gpu_hours_actual=rec['gpu_hours_actual'],physical_gpu_hours_actual=rec['physical_gpu_hours_actual'])
if status!='COMPLETE':
    append_results(BUS/'RESULTS.jsonl',[{'session':'B','time':rec['time'],'model':'C2-c1178 alpha1 + W-PL all5036 e4','checkpoint':'C2-c1178','recipe':'23-input memory regression baseline/fix; unchanged models','epoch':4,'metric':'infrastructure_failure','value':'Diagnostic infrastructure failure; see retained remote log','clips':0,'samples':0,'job':job,'physical_gpu_hours':rec['physical_gpu_hours_actual'],'next':'Diagnose the retained error before retry; no ASR verdict'}])
    print(json.dumps({'job':job,'status':status,'physical_gpu_hours':rec['physical_gpu_hours_actual']}));raise SystemExit
print(json.dumps({'job':job,'status':'COLLECTED','summaries':{arm:load(out/arm/'panel.summary.json') for arm in ['baseline','fixed']}}))

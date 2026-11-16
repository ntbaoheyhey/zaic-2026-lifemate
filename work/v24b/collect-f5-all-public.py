"""Collect B4's BEST-LLM comparison and retain complete timing evidence."""
import json,math,statistics
from pathlib import Path
from kaggle_common import BUS,authenticate,load,sha,now,edit_claims,locked,atomic_json
from v22_public import assemble
from v22_results import append_results
from v23_asr_measurements import latency_summary
JOB='v23b-f5-c1646-wpm-all-public-01';done=BUS/'v23B-B4.done'
if done.exists():
    print('B4 already DONE');raise SystemExit
claims=load('outputs/handoff/kaggle-claims.json')['claims'];matches=[c for c in claims if c['job']==JOB]
if not matches:
    print('B4 public not launched');raise SystemExit
c=matches[0];assert c['session']=='V23B'
api,_=authenticate(c['account']);status=str(api.kernels_status(c['kernel_slug']).status).split('.')[-1]
with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
    r=next(x for x in d['claims'] if x['job']==JOB);r.update(last_verified_at=now().isoformat(),last_remote_status=status)
if status not in ['COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED']:
    print(json.dumps({'job':JOB,'status':status}));raise SystemExit
out=Path('outputs/kaggle')/JOB/'collected';out.mkdir(parents=True,exist_ok=True)
if not (out/'collection.json').exists():
    pattern=r'^(p[01]/(public([.](run|traces))?[.]jsonl?|public[.]log|input-provenance[.]json)|install[.]log|wall-result[.]json)$'
    cursor=None
    while True:
        files,cursor=api.kernels_output(c['kernel_slug']+'/1',str(out),file_pattern=pattern,quiet=True,force=False,page_size=100,page_token=cursor)
        if not cursor:break
    q=api.quota_view().gpu_quota;assert q.time_reserved.total_seconds()==0
    remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
    receipt={'job':JOB,'time':now().isoformat(),'remote_status':status,'gpu_hours_actual':c['quota_at_claim']-remaining,'physical_gpu_hours_actual':2*(c['quota_at_claim']-remaining),'quota_remaining':remaining,'files_sha256':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}}
    atomic_json(out/'collection.json',receipt)
else:receipt=load(out/'collection.json')
with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
    r=next(x for x in d['claims'] if x['job']==JOB);r.update(status='done',collected_at=receipt['time'],gpu_hours_actual=receipt['gpu_hours_actual'],physical_gpu_hours_actual=receipt['physical_gpu_hours_actual'])
assert status=='COMPLETE','Diagnose retained shard failure'
output=Path('outputs/public/v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl')
validation=load(output.with_suffix('.validation.json')) if output.exists() else assemble(Path.home()/'Downloads/train+public_test',[out/'p0',out/'p1'],output)
assert validation['samples']==634 and validation['kit_validation_exit']==0
traces=[json.loads(line) for i in (0,1) for line in (out/f'p{i}/public.traces.jsonl').read_text().splitlines()]
assert len(traces)==634
pre=load(Path('kaggle/jobs')/JOB/'cpu-preflight.json');timing=latency_summary(traces)
atomic_json(out/'latency-summary.json',timing)
per_sample=[{'id':r['id'],'total_seconds':r['elapsed_seconds'],'asr_seconds':r['asr_seconds'],'agent_including_tools_seconds':r['agent_elapsed_seconds'],'dispatch_and_cleanup_seconds':r['elapsed_seconds']-r['asr_seconds']-r['agent_elapsed_seconds'],'execution_error':bool(r.get('execution_error')),'timed_out':bool(r.get('timed_out')),'watchdog_seconds':r.get('watchdog_seconds')} for r in traces]
def stats(values):
    values=sorted(values)
    return {'n':len(values),'p50':statistics.median(values),'p95':values[math.ceil(.95*len(values))-1],'max':max(values),'over_30':sum(t>30 for t in values),'over_50':sum(t>50 for t in values)}
lat={'job':JOB,'all_samples':stats([r['total_seconds'] for r in per_sample]),'successful_samples':stats([r['total_seconds'] for r in per_sample if not r['execution_error'] and not r['timed_out']]),'execution_errors':sum(r['execution_error'] for r in per_sample),'watchdog_50_confirmed':all(r['watchdog_seconds']==50 for r in per_sample),'samples':per_sample,'trace_sha256':{str(out/f'p{i}/public.traces.jsonl'):sha(out/f'p{i}/public.traces.jsonl') for i in (0,1)}}
with locked(BUS/'v23B-latency.json'):
    d=load(BUS/'v23B-latency.json')
    existing=next((r for r in d['runs'] if r['job']==JOB),None)
    if existing is not None:
        assert existing==lat,'Conflicting retained latency result'
    else:
        d['runs'].append(lat);d['time']=now().isoformat();atomic_json(BUS/'v23B-latency.json',d)
row={'session':'B','time':now().isoformat(),'model':'F5-c1646 alpha1 + W-PM all5036 e6','checkpoint':'F5-c1646','recipe':'Current BEST F5 alpha1; all-train WPM public-winning4+2 schedule;generic GPU-validated ASR memory fix','epoch':6,'metric':'public_file_validated','value':True,'clips':1933,'samples':634,'job':JOB,'file':str(output),'asr':'W-PM all5036 e6','watchdog':50,'empty':validation['empty'],'baseline_empty_same_llm_wpm_e4':64,'baseline_empty_c2_wpm_e4':65,'timeouts':validation['timeouts'],'execution_errors':lat['execution_errors'],'sha256':validation['sha256'],'kit_validation_exit':0,'public_score':None,'memory_fix_commit':pre['memory_fix_commit'],'latency':lat['all_samples'],'asr_final_changed':False,'request_to_A':'New B4 ASR comparison with the BEST LLM. Rank with F5+WPLall for the remaining authorized slots; user uploads.'}
row.update(baseline_empty_same_llm_wpl_all=53,baseline_public_same_llm_wpl_all=52.35,baseline_public_same_llm_wpm_e4=49.68,request_to_A=('Eligible for A slot ranking under v24-B empties<=50 gate;user uploads.' if validation['empty']<=50 else 'No slot requested: v24-B empties gate failed;retain fallback configuration and latency evidence.'))
append_results(BUS/'RESULTS.jsonl',[row])
with locked(BUS/'PUBLIC.md'):
    p=BUS/'PUBLIC.md';s=p.read_text()
    if str(output) not in s:
        s+='\n\n| File | Maker | LLM | ASR | Empty | Timeouts | Public | Evidence |\n|---|---|---|---|---:|---:|---|---|\n| '+str(output)+' | B | F5-c1646 alpha1 | W-PM all5036 epoch6 | '+str(row['empty'])+' (vs53 current BEST, same F5) | '+str(row['timeouts'])+' | pending | B4;validated memoryfix;T4 max '+format(lat['all_samples']['max'],'.2f')+'s;'+row['sha256']+' |\n';p.write_text(s)
with locked(BUS/'B2A.json'):
    d=load(BUS/'B2A.json');d['asr_all_public']={**row,'status':('READY_ELIGIBLE_FOR_SLOT' if row['empty']<=50 else 'FALLBACK_ONLY_NO_SLOT')};d['fallback_stack']={**row,'params_conservative':pre['conservative_total'],'build_only_if':'WPL latency or memory problem cannot be fixed','slot_eligible':row['empty']<=50};d['eval_request']={'file':str(output),'sha256':row['sha256'],'empty':row['empty'],'eligible':row['empty']<=50,'request_slot':row['empty']<=50,'reason':'v24-B empties gate<=50;baseline53;A ranks slots;user uploads'};d['updated']=row['time'];atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines=[('B4 DONE:F5-c1646 alpha1+WPM all e6;'+str(output)+';empty'+str(row['empty'])+' vs53BEST;v24 slot gate<=50;score pending.' if x.startswith('B4') else x) for x in lines];lines[-1]='Updated: '+row['time'];p.write_text('\n'.join(lines)+'\n')
atomic_json(done,row)
print(json.dumps(row))

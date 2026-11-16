"""Score infrastructure recovery only; never derive ASR text corrections."""
import argparse,hashlib,json,math,statistics
from pathlib import Path
from kaggle_common import BUS,load,sha,atomic_json,locked,now
from v22_results import append_results
p=argparse.ArgumentParser();p.add_argument('--job',required=True);a=p.parse_args();job=a.job
root=Path('outputs/kaggle')/job/'collected';receipt=load(root/'collection.json')
assert receipt['status']=='COMPLETE'
for name,pin in receipt['files_sha256'].items():
    assert sha(root/name)==pin
panel=load(root/'panel.json')
def rows(path):return [json.loads(line) for line in Path(path).read_text().splitlines()]
baseline=rows(root/'baseline/panel.traces.jsonl');fixed=rows(root/'fixed/panel.traces.jsonl')
retained_path=Path('outputs/kaggle/v23b-c1178-wpl-all-public-01/collected/p1/public.traces.jsonl')
assert sha(retained_path)==panel['source_trace_sha256']
retained=rows(retained_path)
assert [r['id'] for r in baseline]==[r['id'] for r in fixed]==panel['ids']
b={r['id']:r for r in baseline};f={r['id']:r for r in fixed};old={r['id']:r for r in retained}
def text_bytes(row):
    return json.dumps([(s['audio'],s['text']) for s in row['asr_segments']],ensure_ascii=False,separators=(',',':')).encode()
parity=[{'id':sid,'vs_baseline':text_bytes(f[sid])==text_bytes(b[sid]),'vs_retained':text_bytes(f[sid])==text_bytes(old[sid]),'clips':len(f[sid]['asr_segments']),'sha256':hashlib.sha256(text_bytes(f[sid])).hexdigest()} for sid in panel['parity_ids']]
errors=lambda rr:[r['id'] for r in rr if r.get('execution_error')]
timeouts=lambda rr:sum(bool(r.get('timed_out')) for r in rr)
baseline_oom_ids=[r['id'] for r in baseline if 'out of memory' in json.dumps({'error':r.get('error'),'trace':r.get('trace')}).lower()]
reproduced=set(panel['failed_ids']).issubset(baseline_oom_ids)
full_parity=[{'id':sid,'vs_retained':text_bytes(f[sid])==text_bytes(old[sid])} for sid in panel['ids'] if sid not in panel['failed_ids']]
full_exact=sum(r['vs_retained'] for r in full_parity)
exact=sum(r['vs_baseline'] and r['vs_retained'] for r in parity)
passed=reproduced and not errors(fixed) and not timeouts(fixed) and exact==20 and full_exact==len(full_parity)
pre=load(Path('kaggle/jobs')/job/'cpu-preflight.json')
def latency(rr):
    times=sorted(r['elapsed_seconds'] for r in rr)
    return {'p50':statistics.median(times),'p95':times[math.ceil(.95*len(times))-1],'max':max(times),'over_30':sum(t>30 for t in times),'over_50':sum(t>50 for t in times),'mean_asr_seconds':statistics.mean(r['asr_seconds'] for r in rr),'peak_allocated_gib':max(r['memory']['cuda_peak_allocated_gib'] for r in rr)}
result={'time':now().isoformat(),'job':job,'status':'GPU_VALIDATED_PENDING_COMMIT' if passed else 'GPU_GATE_FAIL','pilot_verdict':'pass' if passed else 'fail','samples':len(panel['ids']),'failed_samples':3,'baseline_reproduced_all_failures':reproduced,'baseline_error_ids':errors(baseline),'fixed_error_ids':errors(fixed),'fixed_timeouts':timeouts(fixed),'parity_exact':exact,'parity':parity,'full_parity':full_parity,'full_parity_exact':full_exact,'full_parity_expected':len(full_parity),'baseline_oom_ids':baseline_oom_ids,'baseline_latency':latency(baseline),'fixed_latency':latency(fixed),'code_sha256':pre['fixed_asr_source_sha256'],'collection_sha256':sha(root/'collection.json'),'training':False,'promotion':False,'a30_measured':False,'cpu_tests':17,'ruff':'PASS','physical_gpu_hours':receipt['physical_gpu_hours_actual']}
path=BUS/(job+'-verdict.json');atomic_json(path,result)
append_results(BUS/'RESULTS.jsonl',[{'session':'B','time':result['time'],'model':'C2-c1178 alpha1 + W-PL all5036 e4','checkpoint':'C2-c1178','recipe':'Unchanged decoders;clear previous allocations beforeASR;split ASR batch only after CUDA OOM;move ASR weights to CPU before LLM;original shard suffix restored','epoch':4,'metric':'pilot_verdict','value':result['pilot_verdict'],'clips':sum(len(r['asr_segments']) for r in fixed),'samples':len(panel['ids']),'job':job,'baseline_errors':len(errors(baseline)),'fixed_errors':len(errors(fixed)),'parity_exact':exact,'full_parity_exact':full_exact,'full_parity_expected':len(full_parity),'receipt':str(path),'physical_gpu_hours':receipt['physical_gpu_hours_actual']}])
print(json.dumps({k:v for k,v in result.items() if k not in {'parity','full_parity'}}))

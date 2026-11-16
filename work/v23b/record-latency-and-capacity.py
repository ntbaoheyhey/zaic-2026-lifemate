import math,statistics,json,shutil
from pathlib import Path
from kaggle_common import BUS,load,atomic_json,locked,now
from v22_results import append_results
jobs=['v23b-c1178-wpm-e6-public-02','v23b-c1178-wpl-public-01','v23b-c1178-wpl-all-public-01']
report={'time':now().isoformat(),'official_limit_seconds':30,'official_limit_source':'User codex-v23-B.md section 0.1','measurement_watchdog_seconds':50,'hardware':'T4','a30_measured':False,'percentile_method':'nearest rank','runs':[]}
for job in jobs:
    files=sorted((Path('outputs/kaggle')/job/'collected').glob('p*/public.traces.jsonl'))
    if not files:
        continue
    records=[]
    for file in files:
        for line in file.read_text().splitlines():
            r=json.loads(line)
            t=r['elapsed_seconds']
            a=r.get('asr_seconds'); g=r.get('agent_elapsed_seconds')
            records.append({'id':r['id'],'total_seconds':t,'asr_seconds':a,'agent_including_tools_seconds':g,'dispatch_and_cleanup_seconds':t-a-g if isinstance(a,(int,float)) and isinstance(g,(int,float)) else None,'execution_error':bool(r.get('execution_error')),'timed_out':bool(r.get('timed_out')),'watchdog_seconds':r.get('watchdog_seconds')})
    times=sorted(x['total_seconds'] for x in records)
    complete=sorted(x['total_seconds'] for x in records if not x['execution_error'] and not x['timed_out'])
    def stats(values):
        return {'n':len(values),'p50':statistics.median(values),'p95':values[math.ceil(.95*len(values))-1],'max':max(values),'over_30':sum(t>30 for t in values),'over_50':sum(t>50 for t in values)}
    from kaggle_common import sha
    report['runs'].append({'job':job,'all_samples':stats(times),'successful_samples':stats(complete),'execution_errors':sum(r['execution_error'] for r in records),'watchdog_50_confirmed':all(r['watchdog_seconds']==50 for r in records),'trace_sha256':{str(f):sha(f) for f in files},'samples':records})
atomic_json(BUS/'v23B-latency.json',report)
print(json.dumps([{k:v for k,v in row.items() if k not in ['samples','trace_sha256']} for row in report['runs']]))
with locked(BUS/'B2A.json'):
    d=load(BUS/'B2A.json')
    d['latency_measurement']={'status':'MEASURED_T4','time':report['time'],'path':str(BUS/'v23B-latency.json'),'official_limit_seconds':30,'measurement_watchdog_seconds':50,'a30_measured':False,'latest_summary':report['runs'][-1]['all_samples'],'request_to_A':'Every future public run must record per-sample total latency and counts over30/50;50s is measurement only, not the official limit.'}
    d['released_to_C']=[{**r,'status':'RECLAIMED','reclaimed_at':d['account_reclaim']['time']} if r['account']=='acc18' else r for r in d.get('released_to_C',[])]
    if not any(r.get('account')=='acc18' and r.get('released_at','')>='2026-11-14T09:30' for r in d['released_to_A']):
        d['released_to_A'].append({'account':'acc18','status':'AVAILABLE_TO_A','released_at':report['time'],'available_until':'2026-11-15T18:00:00+07:00','hours':30.0,'gpu_hours_remaining':30.0,'reason':'Reclaimed unused C allocation. B runs required OOM/parity pilot on acc20 and B4 on acc19; no other ready B pilot (B9 licence unclear). A may use the capacity now under pilot-first rules.','live_check_required_before_push':True,'inventory_receipt':'outputs/handoff/v22/v23B-acc18-reclaim-check.json'})
    d['account_reclaim']['next']='Lent to A now; B memory-safety pilot uses acc20 before B4 F5 public'
    d['updated']=report['time'];atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines()
    lines=[('acc18 RECLAIMED30h then lent to A now;C queue closed/B9 licence unclear;B2A released_to_A records capacity.' if x.startswith('Intent: live-check') else 'Latency DONE:v23B-latency.json;official30s/eval50s;latest p50/p95/max recorded;A30 unmeasured.' if x.startswith('Latency:') else x) for x in lines]
    lines[-1]='Updated: '+report['time'];p.write_text('\n'.join(lines)+'\n')

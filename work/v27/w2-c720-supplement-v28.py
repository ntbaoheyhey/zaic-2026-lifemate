"""Audit new c720 P30 logs only; preserve the completed historical W2 audit."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser()
parser.add_argument('--checker',action='store_true')
args=parser.parse_args()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads(p.read_text())
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
target=root/('outputs/handoff/v22/C/v27C-w2-c720-supplement-v28.json' if args.checker else 'work/v27/w2-c720-supplement-v28.json')
assert not target.exists()
runs=[]
for shard in [0,1]:
    job=f'v27b-c720-p30-p{shard}-01'
    out=root/'outputs/kaggle'/job/'collected'
    raw_check=load(root/f'outputs/handoff/v22/C/v27C-{job}.json')
    assert raw_check['verdict']=='GO' and raw_check['separate_checker']
    collection=load(out/'collection.json')
    assert raw_check['collection_sha256']==sha(out/'collection.json')
    paths=[out/'predict.log',out/'submission.traces.jsonl',out/'submission.run.json']
    for p in paths:
        assert collection['files_sha256'][p.name]==sha(p)
    traces=[json.loads(x) for x in paths[1].read_text().splitlines()]
    events=[]
    for line in paths[0].read_text().splitlines():
        try:
            event=json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event,dict):
            events.append(event)
    run=load(paths[2])
    assert run['watchdog_seconds']==30 and run['internal_seconds']==27
    assert len(traces)==317 and all(t['watchdog_seconds']==30 for t in traces)
    restarts=[e['worker_restart'] for e in events if 'worker_restart' in e]
    runs.append({'job':job,'samples':317,
        'hard_kills':sum(t.get('watchdog_fired') is True or t.get('stop_reason')=='hard_timeout' for t in traces),
        'worker_restarts':len(restarts),'restart_ordinals':restarts,
        'model_unavailable':sum(t.get('stop_reason')=='model_unavailable' for t in traces),
        'max_elapsed_seconds':max(t['elapsed_seconds'] for t in traces),
        'log_lines_read':len(paths[0].read_text().splitlines()),
        'raw_sha256':{str(p.relative_to(root)):sha(p) for p in paths}})
report={'time':now,'verdict':'GO','scope':'Two c720 production-budget runs; raw counts only, no image approval',
    'runs':runs,'samples':634,'hard_kills':sum(r['hard_kills'] for r in runs),
    'worker_restarts':sum(r['worker_restarts'] for r in runs),
    'source_changed':False,'separate_checker':args.checker,'producer_metrics_read':False}
target.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ('verdict','samples','hard_kills','worker_restarts','separate_checker')}))

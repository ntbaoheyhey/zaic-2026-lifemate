"""Read every retained S2/S3/c720 production-budget trace and full prediction log."""
import collections
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
(root/'research/lifemate/v27-LEARN.md').open('a').write(f'\n## V28 W2 restart-cap audit — {now}\nSource: exact f616445c runtime, entrypoint, qualification policy and all retained S2/S3 P30 full logs and traces; c720 P30 follows when terminal. Read every log and trace, count hard_timeout/watchdog_fired and explicit worker_restart events separately from soft deadlines. Code admits first startup plus3 restarts. Production policy actually uses internal_seconds27 (not27.5 in the prose), work cutoff28.5 with1.5 cleanup reserve. Keep qualified source unchanged if no observed hard kills; observations cannot prove future private runs cannot exhaust the cap.\n')
(root/'research/lifemate/LEARN-NOTES.md').open('a').write(f'- [V28 {now[11:16]}] W2: đọc runtime f616445c và toàn bộ log/trace P30 → đếm hard kill/restart; mã thật dừng mềm27 giây, watchdog làm việc28,5 giây; giữ nguồn nếu không có hard kill.\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
commit='f616445c4b17ac671406813d2f2d62c985e3b3f4'
source={}
for rel in ['scripts/v22_release_runtime.py','scripts/v22_release_entrypoint.py','scripts/v24_release_qualification.py']:
    raw=subprocess.check_output(['git','show',commit+':'+rel],cwd=root)
    assert raw==(root/'.worktrees/ship'/rel).read_bytes()
    source[rel]=hashlib.sha256(raw).hexdigest()
rows=[]
for out in sorted((root/'outputs/kaggle').glob('v27b-*-p30-p*-*/collected')):
    job=out.parent.name
    if not any(job.startswith('v27b-'+x+'-') for x in ['s2pre','s3','c720']):
        continue
    trace=out/'submission.traces.jsonl'
    log=out/'predict.log'
    if not trace.exists() or not log.exists():
        continue
    traces=[json.loads(s) for s in trace.read_text().splitlines()]
    assert all(t['watchdog_seconds']==30 for t in traces)
    events=[]
    for line in log.read_text().splitlines():
        try:
            event=json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event,dict):
            events.append(event)
    run=json.loads((out/'submission.run.json').read_text())
    assert run['watchdog_seconds']==30 and run['samples']==len(traces)
    hard=[t['id'] for t in traces if t.get('stop_reason')=='hard_timeout' or t.get('watchdog_fired')]
    restarts=[e['worker_restart'] for e in events if 'worker_restart' in e]
    rows.append({'job':job,'samples':len(traces),'hard_kills':len(hard),'hard_kill_ids':hard,
        'worker_restarts':len(restarts),'restart_ordinals':restarts,
        'model_unavailable':sum(t.get('stop_reason')=='model_unavailable' for t in traces),
        'worker_exit':sum(t.get('stop_reason')=='worker_exit' for t in traces),
        'soft_deadlines':sum(t.get('stop_reason')=='soft_deadline' for t in traces),
        'max_elapsed_seconds':max(t['elapsed_seconds'] for t in traces),
        'internal_seconds':run['internal_seconds'],
        'stop_reasons':dict(collections.Counter(t.get('stop_reason') for t in traces)),
        'raw_sha256':{str(p.relative_to(root)):sha(p) for p in [trace,log,out/'submission.run.json']}})
assert len(rows)>=6
report={'time':now,'scope':'All collected S2/S3/c72030s runs; future c720 jobs excluded until collected',
    'source_commit':commit,'source_sha256':source,'runs':rows,'total_samples':sum(r['samples'] for r in rows),
    'hard_kills':sum(r['hard_kills'] for r in rows),'worker_restarts':sum(r['worker_restarts'] for r in rows),
    'max_restarts_in_one_run':max(r['worker_restarts'] for r in rows),
    'can_exhaust_cap_in_principle':True,'source_change_authorized':False,
    'finding':'First startup plus3 restarts; a fourth worker loss leaves later samples model_unavailable. No observed production-budget hard kill/restart supports retaining exact source; it is not a guarantee on unseen inputs or hardware.',
    'c720_P30_pending':not any(r['job'].startswith('v27b-c720-') for r in rows)}
target=root/'work/v27/w2-restart-risk-v28.json'
assert not target.exists()
target.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['total_samples','hard_kills','worker_restarts','max_restarts_in_one_run','c720_P30_pending']}))
for r in rows:
    print(json.dumps({k:r[k] for k in ['job','samples','hard_kills','worker_restarts','soft_deadlines','max_elapsed_seconds']}))

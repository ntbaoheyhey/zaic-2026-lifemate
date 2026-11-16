"""Recompute the W2 audit independently from every pinned full log and raw trace."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[3]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
p=root/'work/v27/w2-restart-risk-v28.json'
reported=json.loads(p.read_text())
checked=[]
for row in reported['runs']:
    out=root/'outputs/kaggle'/row['job']/'collected'
    for name,pin in row['raw_sha256'].items():
        assert sha(root/name)==pin
    traces=[json.loads(x) for x in (out/'submission.traces.jsonl').read_text().splitlines()]
    hard=sum(x.get('watchdog_fired') is True or x.get('stop_reason')=='hard_timeout' for x in traces)
    restarts=[]
    for line in (out/'predict.log').read_text().splitlines():
        try:
            item=json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item,dict) and 'worker_restart' in item:
            restarts.append(item['worker_restart'])
    assert len(traces)==row['samples']==317 and hard==row['hard_kills']
    assert restarts==row['restart_ordinals'] and len(restarts)==row['worker_restarts']
    assert all(x['watchdog_seconds']==30 for x in traces)
    checked.append({'job':row['job'],'samples':len(traces),'hard_kills':hard,'restarts':len(restarts)})
assert sum(x['samples'] for x in checked)==reported['total_samples']==1902
assert sum(x['hard_kills'] for x in checked)==reported['hard_kills']==0
assert sum(x['restarts'] for x in checked)==reported['worker_restarts']==0
for rel,pin in reported['source_sha256'].items():
    assert sha(root/'.worktrees/ship'/rel)==pin
assert 'V28 W2 restart-cap audit' in (root/'research/lifemate/v27-LEARN.md').read_text()
report={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'verdict':'GO','separate_checker':True,
    'audit_sha256':sha(p),'raw_recomputed':True,'runs':checked,'hard_kills':0,'worker_restarts':0,
    'source_changed':False,'c720_pending':True,'scope':'Retained S2/S3 30-second evidence only; no future guarantee or c720 qualification'}
target=root/'outputs/handoff/v22/C/v27C-w2-restart-risk-v28.json'
assert not target.exists()
target.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'verdict':'GO','runs':len(checked),'samples':1902,'hard_kills':0,'worker_restarts':0}))

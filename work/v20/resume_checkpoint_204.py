from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import json

now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
findings = Path('research/lifemate/V20-FINDINGS.jsonl')
items = [
    {'id': 'v20.4-heartbeat-rebound', 'time': now, 'claim': 'Exactly one LifeMate heartbeat is ACTIVE at15-minute interval in the resumed current chat;14 other LifeMate heartbeats PAUSED. Prompt exactly matches requested section0.3 reminder.', 'evidence': 'work/v20/schedule-verification-204.json', 'status': 'confirmed'},
    {'id': 'v20-g0-startup-diagnosis-204', 'time': now, 'claim': 'G0-A failed before its first optimizer step: logits_to_keep indices were on embedding GPU0 while final hidden states were on GPU1. G0-R failed before model setup because no exactly pinned training/run.json was found. Neither result evaluates model quality; one diagnosed retry remains authorized within original budgets.', 'evidence': ['outputs/kaggle/v20-g0-a-01/collected/training.log', 'outputs/kaggle/v20-g0-r-01/collected/zaic26-v20-g0-r-01.log'], 'status': 'confirmed'},
]
existing = {json.loads(line).get('id') for line in findings.read_text().splitlines()}
with findings.open('a') as f:
    for r in items:
        if r['id'] not in existing:
            f.write(json.dumps(r) + '\n')
results = Path('outputs/handoff/v20/RESULTS.jsonl')
existing = {json.loads(line).get('run_id') for line in results.read_text().splitlines()}
with results.open('a') as f:
    for job in ['v20-g0-r-01', 'v20-g0-a-01']:
        run_id = job + '-terminal'
        if run_id in existing:
            continue
        c = json.loads((Path('outputs/kaggle') / job / 'collected/collection.json').read_text())
        f.write(json.dumps({'run_id': run_id, 'job': job, 'time': now, 'status': 'STARTUP_ERROR', 'gate_verdict': 'unmeasured', 'gpu_hours_actual': c['gpu_hours_actual'], 'evidence': f'outputs/kaggle/{job}/collected/collection.json'}) + '\n')
p = Path('outputs/handoff/v20/BOARD.md')
t = p.read_text().replace('RUNNING acc9 v20-g0-a-01; FP16/all-linear64, unmerged inference; private group verified', 'ERROR collected; first forward index GPU mismatch; one fix pending;0.07948h used, <=1.42052h retry').replace('RUNNING acc4 v20-g0-r-01; private group share verified; 60 updates/4 skips', 'ERROR collected; pinned run lookup failed; one fix pending;0.02557h used, <=1.47443h retry')
p.write_text(t)
p = Path('research/lifemate/V20-NOW.md')
lines = p.read_text().splitlines()
lines[2] = 'GPU acc9 zaic26-v20-g0-a-01: ERROR collected; index-device fix pending;0.07948h used.'
lines[6] = 'Next: fix G0-A index routing and diagnose G0-R pinned input; outputs work/v20/resume-204.json.'
lines[10] = 'Schedule: exactly one15-minute current-chat heartbeat ACTIVE;14 older LifeMate heartbeats PAUSED.'
lines[11] = 'Updated ' + now
p.write_text('\n'.join(lines) + '\n')
Path('work/v20/resume-204.json').write_text(json.dumps({'time': now, 'g0_a': 'startup index device mismatch', 'g0_r': 'pinned run discovery failure', 'legacy_work_preserved': True, 'schedule': 'work/v20/schedule-verification-204.json', 'next': 'diagnosed fixes in train worktree'}, indent=2) + '\n')
print(json.dumps({'time': now, 'checkpoint': 'ready', 'now_lines': len(lines)}))

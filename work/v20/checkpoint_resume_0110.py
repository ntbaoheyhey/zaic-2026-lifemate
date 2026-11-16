import datetime
import json
import os
import tomllib
from pathlib import Path

now = datetime.datetime.now().astimezone().isoformat()
f = Path('research/lifemate/V20-FINDINGS.jsonl')
entries = [
    {'id': 'v20-resume-0110-reconciled', 'time': now, 'claim': 'Resume files supersede the abbreviated summary: G0-B retry was already submitted; R2 input repair had passed1609 tests/31 skips and Ruff, and the selected final adapter had already been privately uploaded. Committed the existing tested repair and merged it; reconciled dataset privacy and exact pins without recreating it. One active15-minute heartbeat still targets this chat;14 older LifeMate schedules remain paused.', 'evidence': ['work/v20/r2-input-transfer/receipt.local.json', '.worktrees/train/work/v20-r2-input-full-tests.log', '.worktrees/train/work/v20-r2-input-ruff.log', 'git show c806b8e', 'work/v20/resume-schedule-0110.json'], 'status': 'confirmed'},
    {'id': 'v20-teacher-pilot-startup-diagnosis', 'time': now, 'claim': 'Teacher pilot01 failed before installation or model loading because the Kaggle temporary directory was absent when writing the worker. Collected terminal output; actual0.004978611h. One retry adds the missing directory creation with0.48h cap; aggregate0.484978611h stays below original0.5h pilot budget. Model suitability remains unmeasured.', 'evidence': ['outputs/kaggle/v20-g2-teacher-pilot-01/collected/collection.json', 'outputs/kaggle/v20-g2-teacher-pilot-01/collected/zaic26-v20-g2-teacher-pilot-01.log', 'kaggle/jobs/v20-g2-teacher-pilot-02/preflight.json'], 'status': 'confirmed'},
]
existing = {json.loads(line).get('id') for line in f.read_text().splitlines() if line.strip()}
with f.open('a') as stream:
    for entry in entries:
        if entry['id'] not in existing:
            stream.write(json.dumps(entry) + '\n')
records = [tomllib.loads(p.read_text()) for p in (Path.home() / '.codex/automations').glob('*/automation.toml')]
records = [r for r in records if 'lifemate' in json.dumps(r).lower()]
schedule = {'time': now, 'active': [{k: r.get(k) for k in ['id', 'status', 'rrule', 'target_thread_id', 'prompt']} for r in records if r.get('status') == 'ACTIVE'], 'paused_count': sum(r.get('status') == 'PAUSED' for r in records), 'current_thread': os.environ.get('CODEX_THREAD_ID')}
assert len(schedule['active']) == 1 and schedule['active'][0]['target_thread_id'] == schedule['current_thread']
Path('work/v20/resume-schedule-0110.json').write_text(json.dumps(schedule, indent=2) + '\n')
p = Path('outputs/handoff/v20/BOARD.md')
lines = p.read_text().splitlines()
for i, line in enumerate(lines):
    if line.startswith('| G0-R |'):
        lines[i] = '| G0-R | Original completed R2 gains from all-layer synthetic training | A152 alpha1/0.35; H50; public only after existing guard | 1.5 | RETRY PREPARED acc4 v20-g0-r-02; exact final adapter in explicit private input;1.45h cap +0.02557h prior;1609 tests/Ruff PASS |'
    if line.startswith('| G2-teacher-pilot |'):
        lines[i] = '| G2-teacher-pilot | Pinned AWQ MoE loads on T4x2 and yields verified rewrites/trajectories | Exact locks + manual>=18/20; state hash + no extra writes; pilot before scale | 0.5 within batch1 cap4 | ERROR collected; missing temporary directory before model load; one fixed retry PREPARED acc7 v20-g2-teacher-pilot-02 cap0.48h +0.00498h prior |'
p.write_text('\n'.join(lines) + '\n')
lines = [
    'v20.4 merged prompt active; resumed ' + now,
    'Gate G0: A/B retries submitted; R input repair merged1609 tests/31 skips and Ruff PASS.',
    'GPU acc9 zaic26-v20-g0-a-02: submitted;cap1.4h; check01:09 VN.',
    'GPU acc10 zaic26-v20-g0-b-02: submitted;cap1.45h; check01:10 VN.',
    'G2 teacher01 ERROR collected; mkdir fix prepared; acc7 retry02 cap0.48h; no quality measurement yet.',
    'G2-a5095 verified; G1 manifest3267 ready; Track A complete: retain ASR2.',
    'Next: CPU-check retry bootstraps, launch R2 acc4/teacher acc7 once; outputs outputs/kaggle/<job>/launch/privacy.json; check01:15.',
    'Waiting on user: nothing; R2 exact selected adapter transferred privately; group access unchanged.',
    'BEST W1-a035: public32.65; A15235.09; unchanged.',
    'On track with section4? yes; R-1 due09:00; G0 decision10:00; runnable: retries then primary research.',
    'Schedule: one15-minute current-chat heartbeat ACTIVE;14 older LifeMate heartbeats PAUSED.',
    'Updated ' + now + '; free disk149GiB.',
]
Path('research/lifemate/V20-NOW.md').write_text('\n'.join(lines) + '\n')
print('Resume state, diagnosis, and preregistration recorded.')

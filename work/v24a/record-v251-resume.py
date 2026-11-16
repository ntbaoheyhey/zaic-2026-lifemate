"""Record verified launch evidence and live pilot observations once."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src']
from autopilot_state import locked
from lifemate.run_io import atomic_json
from v22_results import append_results

bus = Path('outputs/handoff/v22')
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now().astimezone().isoformat()
claims = {c['job']: c for c in load('outputs/handoff/kaggle-claims.json')['claims']}
rows = []
for job, arm, metric in [
    ('v25a-f5syn-a66cfa12eb-both-01', 'F5syn', 'public_job_submitted'),
    ('v24a-f5syn-c-01', 'F5syn-c', 'continuation_job_submitted'),
    ('v251a-f5-s50-dup-01', 'F5-S50', 'v251_training_duplicate_submitted'),
]:
    root = Path('outputs/kaggle') / job / 'launch'
    if job not in claims or not (root / 'privacy.json').exists():
        continue
    claim, privacy = claims[job], load(root / 'privacy.json')
    assert claim['session'] == 'V24A' and claim['notebook_version'] == 1
    assert privacy['verified_private'] and privacy['group_editor_verified']
    assert load(root / 'push-result.json')['versionNumber'] == 1
    rows.append({'session':'A','time':claim['submitted_at'], 'job':job,
                 'arm':arm, 'checkpoint':'F5syn-c4846' if arm.startswith('F5syn') else 'F5-c4554',
                 'sources_seen':4846 if arm.startswith('F5syn') else 4554,
                 'metric':metric,'value':'SUBMITTED_PRIVATE_GROUP_SHARED',
                 'asr':'W-PL','watchdog':50,'timeouts':None,'empty':None,
                 'cap_hours':claim['gpu_hours_estimate'],
                 'finish_by':claim.get('finish_by'),
                 'plan_sha256':sha(root / 'plan.local.json'),
                 'public_score':None,'policy':'v25.1'})

job = 'v24a-f4-c-01'
path = Path('work/v24a') / (job + '-live.log')
observations = []
if path.exists():
    for line in path.read_text().splitlines():
        if not line.startswith('data: '):
            continue
        event = json.loads(line[6:])
        for text in event.get('data', '').splitlines():
            try:
                value = json.loads(text)
            except (ValueError, TypeError):
                continue
            if isinstance(value, dict) and value.get('metric') == 'pilot_verdict':
                observations.append(value)
if observations:
    verdict = observations[-1]
    assert all(v == verdict for v in observations)
    atomic_json(bus / 'v251A-F4-c-live-pilot.json', {
        'time':stamp, 'job':job, 'evidence':str(path), 'sha256':sha(path),
        'scope':'Authenticated live notebook log; final collection verification pending',
        'verdict':verdict,
    })
    print(json.dumps({'job':job,'live_pilot':verdict['value'],
                      'child_audio':verdict['measurements']['A152']['value'],
                      'parent_audio':verdict['parent_measurements']['A152']['value']}))
added = append_results(bus / 'RESULTS.jsonl', rows)
with locked(bus / 'v251A-duplicates.json'):
    path = bus / 'v251A-duplicates.json'
    doc = load(path)
    doc['training'].update(status='ORIGINAL_F5_C_RUNNING_S50_DUPLICATE_IN_PROGRESS',
                           updated_at=stamp, F5_c='Original confirmed RUNNING before duplicate push; no duplicate created')
    atomic_json(path, doc)
print(json.dumps({'launch_results_added':len(added) if isinstance(added,list) else added}))

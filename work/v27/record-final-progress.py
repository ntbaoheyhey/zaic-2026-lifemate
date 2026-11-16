"""Record checked final checkpoints and actual launch status without selecting a ship."""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json

now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
results = root / 'outputs/handoff/v22/RESULTS.jsonl'
records, wave = [], {}
for letter in 'abcdefg':
    path = root / f'outputs/handoff/v22/C/v27C-g1{letter}-final-checkpoint.json'
    if not path.exists():
        continue
    report = json.loads(path.read_text())
    assert report['verdict'] == 'GO'
    records.append({
        'time': now, 'session': 'V27', 'job': report['job'],
        'metric': 'G1-final-checkpoint-independent', 'verdict': 'GO',
        **{k: report[k] for k in ('sources_seen', 'updates', 'skips', 'nonfinite')},
        'checker': str(path.relative_to(root)), 'public_score': None, 'delivery_GO': False,
    })
    arm = {'checkpoint': str(path.relative_to(root)), 'sources_seen': report['sources_seen'],
           'public_score': None, 'delivery_GO': False}
    for panel in ('public', 'a152'):
        job = f'v26a-g1{letter}-final-{panel}-01'
        claim = next((c for c in claims if c['job'] == job), None)
        arm[panel] = ({k: claim.get(k) for k in
                       ('job', 'account', 'status', 'submitted_at', 'expected_end', 'last_remote_status')}
                      if claim else {'job': job, 'status': 'NOT_YET_CLAIMED'})
    wave[report['arm']] = arm
with locked(results):
    old = [json.loads(line) for line in results.read_text().splitlines() if line.strip()]
    with results.open('a') as stream:
        for record in records:
            if not any(row.get('job') == record['job'] and row.get('metric') == record['metric'] for row in old):
                stream.write(json.dumps(record) + '\n')
bus = root / 'outputs/handoff/v22/A2B.json'
with locked(bus):
    data = json.loads(bus.read_text())
    data['v27_final_wave'] = {'time': now, 'arms': wave,
                             'final_llm_selected': False, 'public_results_available': False}
    data['updated_at'] = now
    atomic_json(bus, data)
state_path = root / 'outputs/handoff/v22/V27-NOW.md'
lines = state_path.read_text().splitlines()
lines[0] = now + ' v27 single session active; replaces v26 A/B/C/D'
live = {r['account']: r for r in json.loads((root / 'work/v27/live-vk/summary.json').read_text())}
owned = ['acc' + str(n) for n in (*range(1, 13), *range(14, 22))]
active = {account: [c for c in claims if c.get('account') == account
                   and c.get('status') in {'running', 'claimed'}] for account in owned}
idle = [account for account in owned if not active[account]]
for index, line in enumerate(lines):
    if line.startswith('Idle owned claims now:'):
        lines[index] = 'Idle owned claims now: ' + ','.join(idle) + '. Holds assigned below; fresh complete inventory/quota required before every launch.'
    elif line.startswith('Disk free '):
        lines[index] = f'Disk free {shutil.disk_usage(root).free / 2**30:.2f}GiB at{now[11:16]}; floors80 ordinary/95 build-export-load; B22 fresh download in progress.'
    elif line.startswith('GPU17:'):
        states = []
        for arm, value in wave.items():
            launches = [panel + ':' + value[panel]['status'] for panel in ('public', 'a152')]
            states.append(arm + ' final C GO (' + ','.join(launches) + ')')
        lines[index] = 'GPU' + now[11:16] + ': ' + '; '.join(states) + f'. Other {7 - len(wave)} finals and F5 reference preserved; Proof1 last QUEUED. Inspect table for each actual status.'
    elif line.startswith(('V5 ready:', 'V5:')):
        lines[index] = 'V5: real checkpoint and transport pipeline exercised on ' + '/'.join(wave) + f'; {7 - len(wave)} final blueprints await terminal evidence. Exact checkpoint counts/skips and launch receipts in A2B.v27_final_wave and C; no final public delivery GO yet.'
    elif line.startswith('Code train91cf6da1'):
        lines[index] = line.replace('No final GPU launch from these drafts.', 'Actual final launches now use these checked tools.')
    for account in owned:
        if not line.startswith('| ' + account + ' |'):
            continue
        parts = line.split('|')
        parts[2] = ' ' + ('; '.join(c['job'] + ':' + (c.get('last_remote_status') or 'SUBMITTED')
                                  for c in active[account]) or '0') + ' '
        if account in live:
            row = live[account]
            parts[3] = f" {row['quota_h']:.3f} ({row['time'][11:16]}) "
        if account == 'acc3' and not active[account]:
            parts[4] = ' hold G1a/G1c soup public after G1c complete and both pass; S2 parity reserve '
        if account == 'acc7' and not active[account]:
            parts[4] = ' hold G1a/G1c soup A152 after both pass; quota5.567h supports a bounded evaluation '
        if account in {'acc2', 'acc5', 'acc18'} and active[account]:
            parts[4] = ' collect final measurements and independently score/check; preserve running jobs '
        lines[index] = '|'.join(parts)
state_path.write_text('\n'.join(lines) + '\n')
print(json.dumps({'time': now, 'checked_final_arms': wave, 'final_selection_written': False}))

"""Validate both measured public shards, then hand off their file and idle accounts."""
import datetime
import json
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from autopilot_state import locked
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json
from v22_public import assemble
from v22_results import append_results

bus = Path('outputs/handoff/v22')
jobs = ['v22b-c1178-wpm-public-p0-01', 'v22b-c1178-wpm-public-p1-01']
shards = [Path('outputs/kaggle') / job / 'collected' for job in jobs]
if not all((p / 'collection.json').exists() for p in shards):
    print('WAITING_FOR_PUBLIC_SHARDS')
    raise SystemExit(0)
load = lambda p: json.loads(Path(p).read_text())
assert all(load(p / 'collection.json')['remote_status'] == 'COMPLETE' for p in shards)
original = load('.worktrees/ship/kaggle/jobs/v22b-release-cuda20-s1-01/assets/spec.json')
candidate = load('work/v22b/public-wpm/spec.json')
for key in ('adapter_directory', 'checkpoint_record', 'checkpoint_record_sha256',
            'adapter_sha256', 'training_provenance_sha256', 'base_sha256', 'alpha',
            'inference_transform'):
    assert candidate.get(key) == original.get(key), 'Public LLM differs from Solution1'
output = Path('outputs/public/v22-c2-c1178-alpha1-wpm-public.jsonl')
if not output.exists():
    validation = assemble(Path.home() / 'Downloads/train+public_test', shards, output)
else:
    validation = load(output.with_suffix('.validation.json'))
assert validation['kit_validation_exit'] == 0 and validation['samples'] == 634
assert validation['asr'] == 'W-PM' and validation['watchdog'] == 50
stamp = datetime.datetime.now().astimezone().isoformat()
row = {'session': 'B', 'time': stamp, 'model': 'C2-c1178 alpha1 + W-PM',
       'checkpoint': 'C2-c1178', 'epoch': 4, 'metric': 'public_file_validated', 'value': True,
       'clips': 1933, 'samples': 634, 'job': '+'.join(jobs), 'file': str(output),
       'asr': 'W-PM', 'watchdog': 50, 'empty': validation['empty'],
       'timeouts': validation['timeouts'], 'sha256': validation['sha256'],
       'kit_validation_exit': 0, 'public_score': None}
append_results(bus / 'RESULTS.jsonl', [row])
with locked(bus / 'PUBLIC.md'):
    text = (bus / 'PUBLIC.md').read_text()
    if str(output) not in text:
        text += f'\n## B W-PM public {stamp}\n\n{output}: 634 kit-valid samples; empty={validation["empty"]}; timeouts={validation["timeouts"]}; SHA256={validation["sha256"]}. Same LLM as 35.50, only ASR changes. Await user score; W-PM ships at public >=36.00, otherwise ASR2 stays.\n'
        (bus / 'PUBLIC.md').write_text(text)
with edit_claims(handoff=str(bus / 'B-NOW.md')) as claims:
    releases = []
    for job, shard in zip(jobs, shards):
        claim = next(c for c in claims['claims'] if c['job'] == job)
        if any(c['account'] == claim['account'] and c['status'] in {'running', 'claimed'} for c in claims['claims']):
            continue
        receipt = load(shard / 'collection.json')
        releases.append({'account': claim['account'], 'hours': receipt['quota_remaining_after'],
                         'gpu_hours_remaining': receipt['quota_remaining_after'], 'released_at': stamp,
                         'available_until': '2026-11-14T06:30:00+07:00',
                         'reason': 'B public complete and kit-valid; unused Friday remainder released to A',
                         'after_reset': 'acc17 to A; acc20 remains in B three-account pool',
                         'live_check_required_before_push': True})
    with locked(bus / 'B2A.json'):
        data = load(bus / 'B2A.json')
        data['v22_3']['public'] = row
        data['v22_3']['status'] = 'PUBLIC_READY_TRAINING_CONTINUES'
        existing = {r['account']: r for r in data['released_to_A']}
        for release in releases:
            existing.setdefault(release['account'], release)
        data['released_to_A'] = list(existing.values())
        atomic_json(bus / 'B2A.json', data)
p = bus / 'B-NOW.md'
lines = p.read_text().splitlines()
lines[2] = f'Public READY: {output};634kit-valid;empty{validation["empty"]};timeouts{validation["timeouts"]};await user score.'
lines[5] = 'Running: acc18 W-PL +3 epochs; acc19 W-PM +2 epochs LR1e-5; public accounts released to A until06:30.'
lines[-1] = 'Updated: ' + stamp
p.write_text('\n'.join(lines) + '\n')
atomic_json(bus / 'B-public-wpm.done', row)
print(json.dumps(row))

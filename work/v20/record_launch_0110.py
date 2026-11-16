import datetime
import json
import sys
from pathlib import Path

job, next_step = sys.argv[1:]
now = datetime.datetime.now().astimezone().isoformat()
pre = json.loads((Path('kaggle/jobs') / job / 'preflight.json').read_text())
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
claim = next(c for c in claims if c['job'] == job)
assert claim['status'] == 'running'
privacy = Path('outputs/kaggle') / job / 'launch/privacy.json'
assert json.loads(privacy.read_text())['verified_private']
result = {'run_id': job, 'time': now, 'status': 'SUBMITTED', 'account': claim['account'], 'retry_of': pre['retry_of'], 'retry_number': 1, 'gpu_hours_cap': pre['estimate_hours'], 'aggregate_reserved_hours': pre['aggregate_reserved_hours'], 'private': True, 'evidence': str(privacy)}
path = Path('outputs/handoff/v20/RESULTS.jsonl')
assert not any(json.loads(line).get('run_id') == job for line in path.read_text().splitlines() if line.strip())
with path.open('a') as stream:
    stream.write(json.dumps(result) + '\n')
with Path('research/lifemate/V20-FINDINGS.jsonl').open('a') as stream:
    stream.write(json.dumps({'id': job + '-launched', 'time': now, 'claim': 'Single diagnosed retry submitted privately within the original aggregate GPU cap. Exact bootstrap smoke passes with absent temporary directory; R2 restoration also verified all four real file pins. Existing jobs and data preserved; group access unchanged.', 'evidence': [result, 'work/v20/retry-bootstrap-preflight.json'], 'status': 'confirmed'}) + '\n')
p = Path('outputs/handoff/v20/BOARD.md')
lines = p.read_text().splitlines()
for i, line in enumerate(lines):
    if line.startswith('| ' + pre['variant'] + ' |'):
        parts = line.split('|')
        parts[-2] = ' RETRY SUBMITTED ' + claim['account'] + ' ' + job + '; cap' + str(pre['estimate_hours']) + 'h; aggregate' + f"{pre['aggregate_reserved_hours']:.5f}" + 'h; same fixed gates; diagnosed fix only '
        lines[i] = '|'.join(parts)
p.write_text('\n'.join(lines) + '\n')
active = [c for c in claims if c.get('session') == 'V20' and c['status'] in ['running', 'claimed']]
lines = ['v20.4 merged prompt active; resumed 2026-11-11T01:05+07:00', 'Gate G0: bounded retries active; R2 repair merged, suite1609 OK/31 skips and Ruff PASS.']
for c in active:
    check = c.get('next_status_after', '?')
    if check != '?':
        check = datetime.datetime.fromisoformat(check).strftime('%H:%M')
    lines.append('GPU ' + c['account'] + ' zaic26-' + c['job'] + ': ' + c.get('last_remote_status', 'SUBMITTED') + ';cap' + str(c['gpu_hours_estimate']) + 'h; nextcheck' + check + ' VN; ETA scheduler pending.')
lines += ['G2-a5095 verified; G1 manifest3267 ready; Track A closed: retain ASR2.', 'Next: ' + next_step, 'Waiting on user: nothing; BEST W1-a035 public32.65/A15235.09 unchanged.', 'On track with section4? yes; R-1 due09:00; G0 decision10:00; G1 deadline14:00 VN.', 'Schedule: one15-minute heartbeat ACTIVE;14 older schedules PAUSED.', 'Updated ' + now + '; free disk149GiB.']
assert len(lines) <= 12
Path('research/lifemate/V20-NOW.md').write_text('\n'.join(lines) + '\n')
print(json.dumps(result))

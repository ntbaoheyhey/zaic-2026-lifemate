"""Record the validated C1 file without duplicating measurements."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import locked
from v22_results import append_results
from lifemate.run_io import atomic_json

bus = Path('outputs/handoff/v22')
now = datetime.datetime.now().astimezone().isoformat()
name = 'outputs/public/v22-c2-c1178-alpha1-public.jsonl'
v = json.loads(Path(name).with_suffix('.validation.json').read_text())
assert v['status'] == 'READY_FOR_USER_UPLOAD' and v['kit_validation_exit'] == 0
path = bus / 'PUBLIC.md'
with locked(path):
    text = path.read_text()
    if name not in text:
        text += f'''
## A C1 public handoff {now}

Official kit validation passed for all 634 samples. C1178 uses a 50-second watchdog and sample-batched ASR2; historical C2 public files used 30 seconds and sequential ASR. Prioritize the next available upload slot. The remaining daily slot count is unknown.

| File | Checkpoint | A152@50 | Empty | Timeouts | SHA256 | Public |
|---|---|---|---:|---:|---|---|
| {name} | C2-c1178 alpha1 | 46.637427 (sequential ASR2 baseline) | {v['empty']} | {v['timeouts']} | {v['sha256']} | awaiting user score |
'''
        path.write_text(text)
row = {
    'session': 'A', 'time': now, 'checkpoint': 'C2-c1178', 'arm': 'C1-public',
    'sources_seen': 1178, 'metric': 'public_file_validated', 'value': True,
    'timeouts': v['timeouts'], 'empty': v['empty'], 'asr': 'ASR2',
    'asr_kind': 'qwen', 'batch_all_sample_clips': True, 'watchdog': 50,
    'job': 'v22a-c2-c1178-public-p0-01+v22a-c2-c1178-public-p1-01',
    'samples': 634, 'file': name, 'sha256': v['sha256'],
    'kit_validation_exit': 0, 'public_score': None,
}
print('RESULTS_ADDED', append_results(bus / 'RESULTS.jsonl', [row]))
atomic_json(bus / 'C1.done', row)
p = bus / 'A2-table.md'
p.write_text(p.read_text().replace(
    '| C2-c1178 alpha1 | 1178 | 44.663743 | unmeasured | unmeasured |',
    '| C2-c1178 alpha1 | 1178 | 44.663743 | 100 (v22 @50, batched ASR2) | awaiting user score |',
))
p = bus / 'C1-jobs.json'
d = json.loads(p.read_text())
d.update(status='READY_FOR_USER_UPLOAD', collected_at=now, public_file=name,
         sha256=v['sha256'], empty=v['empty'], timeouts=v['timeouts'])
for job in d['jobs']:
    job['status'] = 'collected'
atomic_json(p, d)
p = bus / 'A-NOW.md'
lines = p.read_text().splitlines()
lines[0] = 'Step C1 DONE and handed to user; F4/D4 Friday RUNNING; A6 RUNNING; F3/D3 next.'
lines[2] = 'C1 READY: outputs/public/v22-c2-c1178-alpha1-public.jsonl; 634 kit-valid; empty100,timeout1; awaiting public score.'
lines[5] = 'A6: acc11 v22a-rationale-01; verified11:40 RUNNING; next11:55; ETA12:42; physical cap12h.'
lines[12] = 'NEXT: launch F3 acc12 then D3 acc14 using fresh remaining quota minus0.7h; C1 collected; B17-20 reserved.'
lines[-1] = 'Updated ' + now
p.write_text('\n'.join(lines) + '\n')

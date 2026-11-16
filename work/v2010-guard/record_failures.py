import datetime
import json
from pathlib import Path

now = datetime.datetime.now().astimezone().isoformat()
facts = []
for arm, job in [('S1', 'v20-s1-seg01'), ('S3', 'v20-s3-seg01')]:
    c = json.loads((Path('outputs/kaggle') / job / 'collected/collection.json').read_text())
    facts.append({'time': now, 'run_id': job, 'status': 'ERROR_BEFORE_TRAINING', 'cause': 'HF HTTP429 during pinned base snapshot metadata', 'gpu_hours_actual': c['gpu_hours_actual'], 'sources_trained': 0, 'quality_measured': False, 'evidence': f'outputs/kaggle/{job}/collected/collection.json'})
with Path('outputs/handoff/v20/RESULTS.jsonl').open('a') as stream:
    for row in facts:
        stream.write(json.dumps(row) + '\n')
finding = {'id': 'v2010-initial-launch-errors', 'time': now, 'claim': 'S1/S3 stop before base load/training on HF HTTP429;combined GPU0.0332839h,no model result. Audio preflight returns403 on a private source before claim/push;0GPU. Repair bounded Retry-After handling and authorized scoped source access before new attempts;preserve all receipts.', 'status': 'confirmed', 'evidence': [r['evidence'] for r in facts] + ['work/v2010-guard/launch-audio-startup.log']}
with Path('research/lifemate/V20-FINDINGS.jsonl').open('a') as stream:
    stream.write(json.dumps(finding) + '\n')
board = Path('outputs/handoff/v20/BOARD.md')
lines = board.read_text().splitlines()
for index, line in enumerate(lines):
    if line.startswith(('| S1 |', '| S3 |')):
        cols = line.split('|')
        cols[-2] = ' ERROR_BEFORE_TRAINING:HF429 metadata;0sources;retry only with bounded server-directed backoff;original receipts preserved '
        lines[index] = '|'.join(cols)
lines += ['', 'DECIDED v20.10: repair observed HF429 with bounded Retry-After waits before S1/S3 new attempts;unchanged recipes/caps/guard,0sources previously trained. Repair audio source access under standing scoped-Viewer authorization before its first GPU attempt. Defer S4 until common downloader is fixed. This can change decision launch readiness.']
board.write_text('\n'.join(lines) + '\n')
path = Path('research/lifemate/V20-NOW.md')
lines = path.read_text().splitlines()
lines[3] = 'Running acc16/zaic26-v20-i13-lr-b-01;checked02:22VN;next02:37VN.'
lines[5] = 'Next: fix HF429 download backoff and audio source403;then fresh S1/S3 launches.'
lines[6] = 'S1/S3 stopped before training (0.033284h);S2 follows I13;audio not pushed.'
lines[-1] = 'Updated ' + now + ';disk81GiB;no model-quality verdict from failed startup.'
path.write_text('\n'.join(lines) + '\n')
print(json.dumps({'recorded': len(facts), 'time': now}))

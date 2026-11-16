"""Wait in the current A task for collection, synthetic or public intake."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from datetime import datetime

sys.path[:0] = ['scripts', 'src']
from lifemate.run_io import atomic_json
from v22_collect import TERMINAL, collect

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--seconds', type=int, default=900)
args = parser.parse_args()
bus = Path('outputs/handoff/v22')
load = lambda path: json.loads(path.read_text())
started = time.monotonic()
baseline_asr = load(bus / 'B2A.json')['asr_final']['sha256']

def public_paths(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from public_paths(child)
    elif isinstance(value, list):
        for child in value:
            yield from public_paths(child)
    elif isinstance(value, str) and value.startswith('outputs/public/') and value.endswith('.jsonl'):
        yield value

print(json.dumps({'event': 'WATCH_STARTED', 'time': datetime.now().astimezone().isoformat(), 'seconds': args.seconds}), flush=True)
while True:
    now = datetime.now().astimezone()
    b, c = load(bus / 'B2A.json'), load(bus / 'C2A.json')
    events = []
    uploaded_batches = {row['batch'] for row in load(bus / 'datasets.json').get('synth_batches', [])}
    for index, entry in enumerate(c.get('synth_batches', []), 1):
        default = f'b{index:02d}'
        name = entry.get('batch', default) if isinstance(entry, dict) else default
        if not isinstance(name, str) or not re.fullmatch(r'[bc]\d+', name):
            name = default
        pin = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        report = bus / 'synth/A-intake' / (name + '-' + pin[:12]) / 'report.json'
        if not report.exists():
            events.append({'event': 'SYNTH_INTAKE_REQUIRED', 'batch': name})
        elif name not in uploaded_batches and load(report).get('status') == 'LOCAL_PASS_PENDING_PRIVATE_UPLOAD':
            events.append({'event': 'SYNTH_UPLOAD_REQUIRED', 'batch': name, 'report': str(report)})
    ledger_path = bus / 'v23A-public-intake.json'
    intake = load(ledger_path) if ledger_path.exists() else {}
    ledger = intake.get('files', {})
    for path in sorted(set(public_paths([b, c]))):
        if Path(path).is_file() and path not in ledger:
            events.append({'event': 'PUBLIC_INTAKE_REQUIRED', 'path': path})
    for score in c.get('public_scores_to_log', []):
        pin = hashlib.sha256(json.dumps(score, sort_keys=True).encode()).hexdigest()
        if pin not in intake.get('logged_score_entries_sha256', []):
            events.append({'event': 'PUBLIC_SCORE_INTAKE_REQUIRED', 'entry_sha256': pin})
    if b['asr_final']['sha256'] != baseline_asr:
        events.append({'event': 'ASR_FINAL_CHANGED', 'name': b['asr_final']['name'], 'epoch': b['asr_final'].get('epoch')})
    claims = load(Path('outputs/handoff/kaggle-claims.json'))['claims']
    active = [row for row in claims if row.get('session') in {'V22A', 'V23A'} and row['status'] in {'claimed', 'running'}]
    for row in active:
        due = row.get('next_status_after')
        if due and now < datetime.fromisoformat(due):
            continue
        result = collect(Path.cwd(), row['job'])
        summary = {key: result.get(key) for key in ['job', 'account', 'time', 'remote_status', 'gpu_hours_actual']}
        print(json.dumps({'event': 'POLL', **summary}), flush=True)
        if result.get('remote_status') in TERMINAL:
            events.append({'event': 'COLLECTED', **summary})
    snapshot = {'time': now.isoformat(), 'active_jobs': [row['job'] for row in active], 'synth_batches': len(c.get('synth_batches', [])), 'events': events}
    atomic_json(bus / 'A-watch-status.json', snapshot)
    if events:
        print(json.dumps(snapshot), flush=True)
        break
    if time.monotonic() - started >= args.seconds:
        print(json.dumps({'event': 'WATCH_BOUNDARY', **snapshot}), flush=True)
        break
    time.sleep(min(15, max(0, args.seconds - (time.monotonic() - started))))

"""Watch the current A task for actionable handoff or collection events."""
import json
import sys
import time
from datetime import datetime
from pathlib import Path
sys.path[:0] = ['scripts', 'src']
from v22_collect import collect, TERMINAL
from lifemate.run_io import atomic_json
bus = Path('outputs/handoff/v22')
started = time.monotonic()
next_heartbeat = 0
while True:
    now = datetime.now().astimezone()
    b = json.loads((bus / 'B2A.json').read_text())
    wpm = b.get('crossfit_transcripts_wpm', {})
    datasets = json.loads((bus / 'datasets.json').read_text())
    if wpm.get('status') == 'READY' and list(datasets['asr']['files'].values()) != [wpm.get('transcripts_sha256')]:
        print(json.dumps({'event': 'WPM_READY', 'time': now.isoformat(), 'clips': wpm.get('clips'), 'empty': wpm.get('empty'), 'cer': wpm.get('cer')}), flush=True)
        break
    claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
    events = []
    for c in claims:
        if c.get('session') not in {'V22A','V23A'} or c.get('status') not in {'claimed', 'running'}:
            continue
        due = c.get('next_status_after')
        if due and now < datetime.fromisoformat(due): continue
        result = collect(Path.cwd(), c['job'])
        summary = {k: result.get(k) for k in ('job', 'time', 'remote_status', 'gpu_hours_actual')}
        print(json.dumps({'event': 'POLL', **summary}), flush=True)
        if result.get('remote_status') in TERMINAL: events.append(summary)
    if events:
        print(json.dumps({'event': 'COLLECTED', 'jobs': events}), flush=True)
        break
    atomic_json(bus / 'A-watch-status.json', {'time': now.isoformat(), 'wpm_status': wpm.get('status'), 'claimed_training_jobs': sum(c.get('session') in {'V22A','V23A'} and c.get('status') == 'running' for c in claims), 'waiting_for_actionable_event': True})
    if time.monotonic() >= next_heartbeat:
        print(json.dumps({'event': 'WATCHING', 'time': now.isoformat(), 'wpm_status': wpm.get('status')}), flush=True)
        next_heartbeat = time.monotonic() + 60
    if time.monotonic() - started >= 900:
        print(json.dumps({'event': 'CHECKPOINT', 'time': now.isoformat()}), flush=True)
        break
    time.sleep(15)

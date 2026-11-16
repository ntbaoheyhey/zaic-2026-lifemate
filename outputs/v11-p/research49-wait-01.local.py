"""Wait for R-owned complete scoring without polling remote jobs or loading a model."""
import json
import os
import subprocess
import time
from pathlib import Path
from autopilot_state import atomic_write, now

base = Path('outputs/v11-p')
record = base / 'research49-wait-01.json'
assert not record.exists()
meta = {'time': now(), 'pid': os.getpid(), 'status': 'waiting-R-complete-comparison', 'model_loaded': False}
atomic_write(record, meta)
deadline = time.monotonic() + 1200
try:
    while time.monotonic() < deadline:
        state = json.loads(Path('outputs/autopilot-state.json').read_text())
        if state.get('user_paused') or state.get('p2_v5', {}).get('user_paused'):
            meta['status'] = 'paused-before-launch'
            break
        ready = Path('outputs/v11-r5-step8-h150-comparison-01.json').is_file()
        free = not any(Path(p).exists() for p in ['outputs/handoff/mac-model.lockdir', 'outputs/handoff/disk-cleanup.lockdir'])
        if ready and free:
            meta.update(status='launching-frozen-runner', launched_at=now())
            atomic_write(record, meta)
            with (base / 'research49-run-01.log').open('x') as log:
                worker = subprocess.Popen(['.venv/bin/python', str(base / 'research49-run-01.local.py')], stdout=log, stderr=subprocess.STDOUT)
                meta.update(status='runner-started', worker_pid=worker.pid)
                atomic_write(record, meta)
                code = worker.wait()
            meta.update(status='complete' if code == 0 else 'runner-error-review-required', exit_code=code)
            break
        time.sleep(10)
    else:
        meta['status'] = 'wait-budget-ended-no-launch'
finally:
    meta['finished_at'] = now()
    atomic_write(record, meta)
    print(json.dumps(meta), flush=True)

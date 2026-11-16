"""Resume only scheduling after download finished while R acquired the shared lock."""
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from autopilot_state import atomic_write, now

base = Path('outputs/v11-p')
record = base / 'research49-wait-02.json'
assert not record.exists()
prior = json.loads((base / 'research49-run-01.json').read_text())
assert prior['status'] == 'error-review-required' and prior['error'].startswith('FileExistsError:')
assert not prior['model_loaded']
assert not (base / 'research49-semantic-heldout-01.json').exists()
assert json.loads(Path('outputs/v11-r5-step8-h150-comparison-01.json').read_text())['paired']['samples'] == 150
weights = Path('models/v11-p-semantic-small')
receipt = json.loads((weights / 'download-receipt.json').read_text())
assert receipt['all_upstream_blob_identities_verified']
meta = {'time': now(), 'pid': os.getpid(), 'status': 'waiting-R-ASR-phase2', 'download_reused': True, 'model_loaded': False, 'no_previous_inference': True}
atomic_write(record, meta)
deadline = time.monotonic() + 2400
try:
    while time.monotonic() < deadline:
        state = json.loads(Path('outputs/autopilot-state.json').read_text())
        if state.get('user_paused') or state.get('p2_v5', {}).get('user_paused'):
            meta['status'] = 'paused-before-launch'
            break
        ready = Path('outputs/v11-r6-agent-train16-01/report.json').is_file()
        free = not any(Path(p).exists() for p in ['outputs/handoff/mac-model.lockdir', 'outputs/handoff/disk-cleanup.lockdir'])
        if ready and free:
            assert shutil.disk_usage('.').free >= 200 * 2**30
            for name, expected in receipt['sha256'].items():
                with (weights / name).open('rb') as stream:
                    assert hashlib.file_digest(stream, 'sha256').hexdigest() == expected
            command = ['.venv/bin/python', 'scripts/p11_mac_job.py', '--job', 'v11-p-semantic-heldout-49', '--output', str(base / 'research49-supervisor-02'), '--seconds', '900', '--', '.venv-p-semantic/bin/python', str(base / 'research49-semantic-heldout-01.local.py')]
            env = {**os.environ, 'PYTHONPATH': 'scripts:src', 'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '1', 'TOKENIZERS_PARALLELISM': 'false', 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'}
            with (base / 'research49-run-02.log').open('x') as log:
                worker = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=env)
                meta.update(status='supervisor-started', worker_pid=worker.pid, launched_at=now())
                atomic_write(record, meta)
                code = worker.wait()
            meta.update(status='complete' if code == 0 else 'error-review-required', exit_code=code)
            break
        time.sleep(10)
    else:
        meta['status'] = 'wait-budget-ended-no-launch'
finally:
    meta['finished_at'] = now()
    atomic_write(record, meta)
    print(json.dumps(meta), flush=True)

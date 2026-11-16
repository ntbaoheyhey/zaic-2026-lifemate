"""One frozen semantic CPU screening after P5 and R5, bounded by a shared lock."""
import hashlib
import json
import os
import shutil
import subprocess
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from autopilot_state import atomic_write, now

base = Path('outputs/v11-p')
plan = json.loads(Path('research/lifemate/v11-p-research49-plan.json').read_text())
record = base / 'research49-run-01.json'
output = base / 'research49-semantic-heldout-01.json'
mac = Path('outputs/handoff/mac-model.lockdir')
cleanup = Path('outputs/handoff/disk-cleanup.lockdir')
model = Path(plan['model_directory'])
owned = False
worker = None
meta = {'time': now(), 'pid': os.getpid(), 'status': 'preconditions', 'model_loaded': False,
        'plan': 'research/lifemate/v11-p-research49-plan.json', 'maximum_lock_seconds': 900}
assert not record.exists() and not output.exists(), 'Never repeat an existing screening'

def active():
    state = json.loads(Path('outputs/autopilot-state.json').read_text())
    assert not state.get('p2_v5', state).get('user_paused'), 'User paused'
    assert shutil.disk_usage('.').free >= 200 * 2**30, 'Disk below NORMAL'

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

active()
assert json.loads((base / 'p5-monitor-01.json').read_text())['status'] == 'submission-validated-review-required'
assert json.loads((base / 'pipeline03-release-window-02.json').read_text())['status'] == 'image-built-structural-smoke-pass'
assert Path('outputs/v11-r5-step8-h150-comparison-01.json').is_file(), 'R owns completion and scoring'
assert not mac.exists() and not cleanup.exists(), 'Do not interrupt another owner'
atomic_write(record, meta)
try:
    frozen = json.loads((base / 'research49-hf-metadata-01.json').read_text())
    assert frozen['revision'] == plan['revision'] and frozen['model'] == plan['model']
    model.mkdir(exist_ok=True)
    manifest = model / 'download-receipt.json'
    assert not manifest.exists(), 'Review existing receipt instead of redownloading'
    hashes = {}
    meta['status'] = 'downloading-pinned-files'; atomic_write(record, meta)
    deadline = time.monotonic() + 600
    for entry in frozen['files']:
        active()
        name = entry['rfilename']
        path = model / name
        assert not path.exists() and not path.with_suffix(path.suffix + '.partial').exists()
        temporary = path.with_suffix(path.suffix + '.partial')
        sha = hashlib.sha256()
        gitsha = hashlib.sha1(f"blob {entry['size']}\0".encode())
        size = 0
        url = f"https://huggingface.co/{plan['model']}/resolve/{plan['revision']}/{name}"
        with urllib.request.urlopen(url, timeout=30) as remote, temporary.open('xb') as local:
            while True:
                active()
                assert time.monotonic() < deadline, 'Download time budget reached'
                block = remote.read(1024 * 1024)
                if not block:
                    break
                size += len(block)
                assert size <= entry['size']
                sha.update(block); gitsha.update(block); local.write(block)
            local.flush(); os.fsync(local.fileno())
        assert size == entry['size']
        if 'lfs' in entry:
            assert sha.hexdigest() == entry['lfs']['sha256']
        else:
            assert gitsha.hexdigest() == entry['blobId']
        os.replace(temporary, path)
        hashes[name] = sha.hexdigest()
        print(json.dumps({'downloaded': name, 'bytes': size, 'sha256': hashes[name]}), flush=True)
    atomic_write(manifest, {'time': now(), 'model': plan['model'], 'revision': plan['revision'],
                 'sha256': hashes, 'source': 'outputs/v11-p/research49-hf-metadata-01.json',
                 'all_upstream_blob_identities_verified': True})
    active()
    assert not cleanup.exists()
    mac.mkdir()
    owned = True
    assert not cleanup.exists()
    owner = {'job': 'v11-p-semantic-heldout-49', 'session': 'P', 'pid': os.getpid(),
             'started_at': now(), 'deadline': (datetime.fromisoformat(now()) + timedelta(seconds=900)).isoformat(),
             'kind': 'CPU-encoder-only', 'model': plan['model'], 'status': 'running'}
    atomic_write(mac / 'owner.json', owner)
    meta.update(status='running', lock_started_at=now(), model_loaded=True); atomic_write(record, meta)
    env = {**os.environ, 'PYTHONPATH': 'scripts:src', 'OMP_NUM_THREADS': '2',
           'OPENBLAS_NUM_THREADS': '1', 'TOKENIZERS_PARALLELISM': 'false',
           'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'}
    with (base / 'research49-semantic-heldout-01.log').open('x') as log:
        worker = subprocess.Popen(['nice', '-n', '15', '.venv-p-semantic/bin/python',
                                   str(base / 'research49-semantic-heldout-01.local.py')],
                                  stdout=log, stderr=subprocess.STDOUT, env=env)
        owner['worker_pid'] = worker.pid; atomic_write(mac / 'owner.json', owner)
        deadline = time.monotonic() + 895
        while worker.poll() is None:
            active()
            assert time.monotonic() < deadline, 'Frozen 15-minute model budget reached'
            time.sleep(2)
        assert worker.returncode == 0, f'Screening exit {worker.returncode}; preserve log'
    result = json.loads(output.read_text())
    assert result['frozen_control_cases_verified'] == {'quota': 299, 'mmr': 299}
    meta.update(status='complete', decision=result['decision'], output=str(output), output_sha256=digest(output))
except BaseException as exc:
    meta.update(status='error-review-required', error=type(exc).__name__ + ': ' + str(exc))
    raise
finally:
    if worker is not None and worker.poll() is None:
        worker.terminate()
        try:
            worker.wait(timeout=10)
        except subprocess.TimeoutExpired:
            worker.kill(); worker.wait()
    if owned:
        owner_path = mac / 'owner.json'
        if owner_path.exists():
            owner = json.loads(owner_path.read_text())
            assert owner['pid'] == os.getpid()
            owner_path.unlink()
        mac.rmdir()
    meta.update(finished_at=now(), lock_released=owned, model_loaded=False)
    atomic_write(record, meta)
    print(json.dumps(meta), flush=True)

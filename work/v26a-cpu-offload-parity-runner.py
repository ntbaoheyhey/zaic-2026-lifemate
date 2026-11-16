"""Run the tiny synthetic parity check only while owning the shared Mac lock."""
import hashlib
import json
import os
import signal
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path('/Users/bao/Documents/ChatGPT/zaic')
SOURCE = ROOT / '.worktrees/train'
BUS = ROOT / 'outputs/handoff/v22/A/g1'
LOCK = ROOT / 'outputs/handoff/mac-model.lockdir'
JOB = 'v26a-cpu-offload-parity-v1'
RECEIPT = BUS / 'cpu-offload-parity-v1.json'
LOG = BUS / 'cpu-offload-parity-v1.log'

def stamp():
    return datetime.now().astimezone().isoformat()

def write(path, data):
    tmp = path.with_name(path.name + '.tmp-' + str(os.getpid()))
    tmp.write_text(json.dumps(data, indent=2) + '\n')
    tmp.replace(path)

if RECEIPT.exists():
    raise SystemExit('Preserve existing parity receipt')
record = {'job': JOB, 'pid': os.getpid(), 'session': 'V26A', 'time': stamp(),
          'status': 'WAITING_FOR_MAC_MODEL_LOCK', 'synthetic_random_model_only': True,
          'user_weights_or_task_data_used': False, 'cuda_memory_reduction_verified': False}
write(RECEIPT, record)
wait_until = time.monotonic() + 1800
while True:
    try:
        LOCK.mkdir()
        break
    except FileExistsError:
        if time.monotonic() >= wait_until:
            record.update(status='LOCK_WAIT_TIMEOUT', finished_at=stamp())
            write(RECEIPT, record)
            raise SystemExit(2)
        time.sleep(5)
child = None
owner = {'job': JOB, 'session': 'V26A', 'pid': os.getpid(), 'started_at': stamp(), 'status': 'running'}
write(LOCK / 'owner.json', owner)
try:
    if (ROOT / 'outputs/handoff/disk-cleanup.lockdir').exists():
        raise RuntimeError('Disk cleanup owns the Mac')
    paths = [ROOT/'work/v26a-cpu-offload-deps', ROOT/'work/v23a/soup-test-deps',
             SOURCE/'src', SOURCE/'scripts', SOURCE/'tests']
    env = os.environ.copy()
    env['PYTHONPATH'] = ':'.join(map(str, paths))
    env['TOKENIZERS_PARALLELISM'] = 'false'
    env['HF_HUB_OFFLINE'] = '1'
    env['TRANSFORMERS_OFFLINE'] = '1'
    names = ['scripts/v22_training.py', 'scripts/v26a_continue.py',
             'scripts/v26a_training_plan.py', 'scripts/v26a_training_worker.py',
             'tests/test_v26a_cpu_offload.py']
    record.update(status='RUNNING', started_at=stamp(),
                  source_sha256={n:hashlib.sha256((SOURCE/n).read_bytes()).hexdigest() for n in names})
    write(RECEIPT, record)
    with LOG.open('x') as log:
        child = subprocess.Popen([str(ROOT/'.venv/bin/python'), '-m', 'unittest',
                                  '-v', 'test_v26a_cpu_offload'], cwd=SOURCE, env=env,
                                 stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = child.wait(timeout=180)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGTERM)
            child.wait(timeout=10)
            raise
    content = LOG.read_text()
    passed = code == 0 and 'Ran 3 tests' in content and 'skipped' not in content
    record.update(status='PASS' if passed else 'FAIL', returncode=code,
                  tests=3, skipped=0 if passed else None,
                  log_sha256=hashlib.sha256(LOG.read_bytes()).hexdigest(), finished_at=stamp())
    write(RECEIPT, record)
    print(json.dumps(record), flush=True)
except BaseException as exc:
    record.update(status='ERROR', error_type=type(exc).__name__, error=str(exc), finished_at=stamp())
    write(RECEIPT, record)
    raise
finally:
    if child is not None and child.poll() is None:
        os.killpg(child.pid, signal.SIGTERM)
        child.wait(timeout=10)
    current = json.loads((LOCK/'owner.json').read_text())
    if current.get('pid') != os.getpid() or current.get('job') != JOB:
        raise RuntimeError('Refuse to release a different Mac lock owner')
    (LOCK/'owner.json').unlink()
    LOCK.rmdir()

import json, os, subprocess, time
from pathlib import Path
from autopilot_state import atomic_write, now

root = Path('outputs/v11-p')
receipt = root / 'repair-terminal-score-waiter-01.json'
assert not receipt.exists()
plan = json.loads((root / 'repair-scoring-plan-01.json').read_text())
output = Path(plan['command'][plan['command'].index('--output') + 1])
supervisor = root / 'v11-p-main-repair-gold152-01-supervisor/run.json'
assert not output.exists()
record = {'time': now(), 'pid': os.getpid(), 'status': 'waiting-terminal', 'score_output': str(output), 'supervisor': str(supervisor), 'deadline_seconds': 1200}
atomic_write(receipt, record)
deadline = time.monotonic() + 1200
try:
    while True:
        run = json.loads(supervisor.read_text())
        if run['status'] == 'complete':
            assert run['returncode'] == 0
            break
        if run['status'] == 'failed':
            raise RuntimeError('Existing repair supervisor failed; no score attempted')
        if time.monotonic() >= deadline:
            raise TimeoutError('Waiting budget reached; existing model is not cancelled')
        time.sleep(10)
    assert not output.exists()
    with (root / 'repair-terminal-score-01.log').open('x') as log:
        child = subprocess.run(plan['command'], env={**os.environ, **plan['environment']}, stdout=log, stderr=subprocess.STDOUT)
    if child.returncode:
        raise RuntimeError(f'Scorer failed: {child.returncode}')
    score = json.loads(output.read_text())
    record.update(status='scored', decision=score['decision'], paired=score['paired'], finished_at=now())
except BaseException as exc:
    record.update(status='failed', error=f'{type(exc).__name__}: {exc}', finished_at=now())
    raise
finally:
    atomic_write(receipt, record)
print(json.dumps(record))

"""Serialize terminal collection after the current four live launch admissions."""
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
launcher_pid = 81000
def emit(value):
    print(json.dumps({'time': datetime.now().astimezone().isoformat(), **value}), flush=True)

while True:
    found = subprocess.run(['ps', '-p', str(launcher_pid), '-o', 'command='], capture_output=True, text=True)
    if found.returncode or 'work/v27/launch-soups-r02.py' not in found.stdout:
        break
    time.sleep(5)

emit({'phase': 'launch_queue_ended_start_collectors'})
for account, job in [('acc21', 'v26a-g1d-final-a152-01'),
                     ('acc18', 'v26a-g1a-final-a152-01'),
                     ('acc1', 'v26a-g1e-final-01')]:
    out = root / 'outputs/kaggle' / job / 'collected/collection.json'
    if not out.exists():
        command = [sys.executable, 'work/v27/run-with-read-retry.py', 'scripts/v26a_kaggle.py',
                   'collect', account, job, '--repo', '.', '--operations-source',
                   'outputs/handoff/v22/A/g1/operations-source-v1', '--session', 'V27']
        log = root / 'work/v27' / (job + '-collect-r02.log')
        assert not log.exists()
        with log.open('w') as stream:
            result = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT)
        emit({'job': job, 'collection_returncode': result.returncode, 'log': str(log.relative_to(root))})
        if result.returncode:
            continue
    if not out.exists():
        emit({'job': job, 'status': 'STILL_NONTERMINAL'})
        continue
    if 'a152' not in job:
        emit({'job': job, 'status': 'TERMINAL_EVIDENCE_COLLECTED_INSPECT_ERROR_LOG'})
        continue
    for check in (False, True):
        cpath = root / 'outputs/handoff/v22/C' / ('v27C-' + job + '.json')
        produced = root / 'outputs/kaggle' / job / 'A152.score.json'
        if (cpath if check else produced).exists():
            emit({'job': job, 'step': 'checker' if check else 'producer', 'status': 'EXISTS_PRESERVED'})
            continue
        command = [sys.executable, 'work/v27/score-final-a152.py', job]
        if check:
            command.append('--checker')
        log = root / 'work/v27' / (job + ('-checker' if check else '-score') + '.log')
        assert not log.exists()
        with log.open('w') as stream:
            result = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT)
        emit({'job': job, 'step': 'checker' if check else 'producer', 'returncode': result.returncode})
        if result.returncode:
            break

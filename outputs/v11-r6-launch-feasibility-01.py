"""Launch the fixed ASR feasibility once, after R5 and shared-lock checks."""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from lifemate.run_io import atomic_json, timestamp
from r11_rationalize import digest
from render_fewshot_training import verify_paths

plan_path = Path('outputs/v11-r6-asr-pair-train16-plan-02.json')
plan = json.loads(plan_path.read_text())
verify_paths(plan['input_sha256'])
assert json.loads(Path('outputs/train-state.json').read_text())['user_paused'] is False
decision_path = Path('outputs/v11-r5-pilot-agent-decision-01.json')
decision = json.loads(decision_path.read_text())
assert decision['status'] == 'complete-both-predetermined-checkpoints'
assert not Path('outputs/handoff/mac-model.lockdir').exists()
assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
assert shutil.disk_usage('.').free >= 120 * 2**30
job = plan['job']
output = Path('outputs') / job
supervisor = Path('outputs') / (job + '-supervisor')
receipt = Path('outputs') / (job + '-launch.json')
log = Path('outputs') / (job + '-launch.log')
assert not any(p.exists() for p in (output, supervisor, receipt, log))
command = [
    '../../.venv-full/bin/python', 'scripts/r11_mac_job.py', '--job', job,
    '--output', str(supervisor), '--seconds', str(plan['supervisor_seconds']),
    '--', '../../.venv-full/bin/python', 'scripts/r11_asr_alternatives.py',
    '--plan', str(plan_path), '--output', str(output),
]
env = dict(os.environ, PYTHONPATH='src:scripts', TOKENIZERS_PARALLELISM='false')
with log.open('x') as handle:
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=handle,
                               stderr=subprocess.STDOUT, env=env, start_new_session=True)
atomic_json(receipt, {
    'time': timestamp(), 'pid': process.pid, 'job': job, 'command': command,
    'plan_sha256': digest(plan_path), 'r5_decision_sha256': digest(decision_path),
    'launcher_sha256': digest(__file__), 'status': 'launched',
})
time.sleep(1)
assert process.poll() is None, log.read_text()[-2000:]
owner = json.loads(Path('outputs/handoff/mac-model.lockdir/owner.json').read_text())
assert owner['pid'] == process.pid and owner['job'] == job and owner['session'] == 'R'
print(json.dumps({'job': job, 'pid': process.pid, 'lock_verified': True}))

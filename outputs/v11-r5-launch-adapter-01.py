import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from r11_rationalize import digest
from render_fewshot_training import verify_paths
from lifemate.run_io import atomic_json, timestamp

parser = argparse.ArgumentParser()
parser.add_argument('--step', type=int, choices=[4, 8], required=True)
args = parser.parse_args()
assert shutil.disk_usage('.').free > 120 * 2**30
state = json.loads(Path('outputs/train-state.json').read_text())
assert state['user_paused'] is False
assert not Path('outputs/handoff/mac-model.lockdir').exists()
control = json.loads(Path('outputs/v11-r5-main-h150-complete-01/report.json').read_text())
assert control['status'] == 'complete' and control['samples'] == 150
verify_paths(control['input_sha256'])
verify_paths(control['files_sha256'])
path = Path('outputs/v11-r5-adapter-evaluation-plan-01.json')
plan = json.loads(path.read_text())
assert digest(plan['control_plan']) == plan['control_plan_sha256']
assert digest('scripts/r11_evaluate_adapter.py') == plan['wrapper_sha256']
for name, expected in plan['source_sha256'].items():
    assert digest(Path('outputs/v11-r5-runtime-pinned-01/lifemate') / name) == expected
item = next(item for item in plan['steps'] if item['step'] == args.step)
assert digest(Path(item['adapter']) / 'report.json') == item['adapter_report_sha256']
assert not Path(item['prediction']).exists()
assert not Path(item['supervisor']).exists()
receipt = Path('outputs') / (item['job'] + '-launch.json')
log = Path('outputs') / (item['job'] + '-launch.log')
assert not receipt.exists() and not log.exists()
env = dict(os.environ, PYTHONPATH=plan['runtime_pythonpath'], TOKENIZERS_PARALLELISM='false')
command = ['../../.venv-full/bin/python', 'scripts/r11_mac_job.py', '--job', item['job'],
           '--output', item['supervisor'], '--seconds', str(item['maximum_seconds']), '--', *item['command']]
with log.open('x') as handle:
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT,
                               env=env, start_new_session=True)
record = {'time': timestamp(), 'job': item['job'], 'pid': process.pid,
          'plan_sha256': digest(path), 'command': command,
          'runtime_pythonpath': plan['runtime_pythonpath'], 'status': 'launched'}
atomic_json(receipt, record)
time.sleep(1)
assert process.poll() is None, log.read_text()[-2000:]
owner = json.loads(Path('outputs/handoff/mac-model.lockdir/owner.json').read_text())
assert owner['pid'] == process.pid and owner['job'] == item['job'] and owner['session'] == 'R'
print(json.dumps({'job': item['job'], 'pid': process.pid, 'lock_verified': True}))

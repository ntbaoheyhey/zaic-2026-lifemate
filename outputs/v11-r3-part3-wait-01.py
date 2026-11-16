"""One-shot continuation of frozen R3 part3 after P quota releases Mac."""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from lifemate.run_io import atomic_json, timestamp
from r11_rationalize import digest

planpath = Path('outputs/v11-r3-launch-plan-01.json')
plan = json.loads(planpath.read_text())
part = plan['parts'][3]
queuepath = Path('outputs/v11-r3-part3-queue-01.json')
assert not queuepath.exists()
record = dict(time=timestamp(), pid=os.getpid(), job=part['job'], status='waiting-Pquota-audio-release', plan_sha256=digest(planpath), maximum_wait_seconds=7200)
atomic_json(queuepath, record)
print(json.dumps(record), flush=True)
start = time.monotonic()
while Path('outputs/handoff/mac-model.lockdir').exists():
    if json.loads(Path('outputs/train-state.json').read_text()).get('user_paused'):
        raise RuntimeError('R user paused; do not launch')
    if time.monotonic() - start > 7200:
        raise TimeoutError('Queue wait expired; no launch')
    time.sleep(20)
assert not json.loads(Path('outputs/train-state.json').read_text()).get('user_paused')
last = json.loads(Path('outputs/handoff/mac-model.json').read_text())
assert last['job'] == 'v11-p-main-quota-audio152-01' and last.get('returncode') == 0 and last['status'] == 'released', last
assert shutil.disk_usage('.').free >= 120 * 2**30
assert digest(planpath) == record['plan_sha256']
assert digest(plan['plan']) == plan['plan_sha256']
assert digest('scripts/r11_rationalize.py') == plan['source_sha256']
assert not Path(part['output']).exists() and not Path(part['supervisor']).exists()
for i in [0,1,2]:
    done = json.loads(Path(plan['parts'][i]['output'], 'run.json').read_text())
    assert done['status'] == 'complete' and done['plan_sha256'] == plan['plan_sha256']
command = ['../../.venv-full/bin/python','scripts/r11_mac_job.py','--job',part['job'],'--output',part['supervisor'],'--seconds',str(part['maximum_seconds']),'--',*part['command']]
child = subprocess.Popen(command)
record.update(status='supervisor-started', supervisor_pid=child.pid, launched_at=timestamp(), disk_free_gib=int(shutil.disk_usage('.').free/2**30), command=command)
atomic_json(queuepath, record)
print(json.dumps(record), flush=True)
code = child.wait()
record.update(status='complete' if code == 0 else 'failed', returncode=code, finished_at=timestamp())
atomic_json(queuepath, record)
print(json.dumps(record), flush=True)
raise SystemExit(code)

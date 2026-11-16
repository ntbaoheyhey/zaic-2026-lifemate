"""Continue this turn's existing smoke through archive verification and handoff."""
import datetime
import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

root = Path('outputs/release/v22-solution1')
deadline = time.monotonic() + 23000
while not (root / 'cpu3-receipt.json').exists():
    checked = subprocess.run([sys.executable, 'work/v22b/check-solution1-smoke.py'],
                             check=True, capture_output=True, text=True)
    report = json.loads(checked.stdout)
    print(json.dumps(report), flush=True)
    if report['status'] != 'running':
        raise SystemExit('CPU smoke did not pass; preserved all evidence and archive staging.')
    if time.monotonic() > deadline:
        raise SystemExit('Finalizer deadline reached; the existing bounded smoke retains ownership.')
    time.sleep(45)

smoke = json.loads((root / 'cpu3-receipt.json').read_text())
assert smoke['status'] == 'PASS'
adjustment = json.loads((root / 'cpu3-vm-memory-adjustment.json').read_text())
running = subprocess.check_output(['docker', 'ps', '--format', '{{.Names}}'], text=True).splitlines()
assert not running, 'New active containers appeared; preserve them and restore resources separately.'
subprocess.run(['docker', 'desktop', 'stop', '--timeout', '45'], check=True)
settings_path = Path.home() / 'Library/Group Containers/group.com.docker/settings-store.json'
settings = json.loads(settings_path.read_text())
for key, value in adjustment['new'].items():
    assert settings.get(key) == value, 'Docker settings changed concurrently; do not overwrite.'
for key, value in adjustment['old'].items():
    if value is None:
        settings.pop(key, None)
    else:
        settings[key] = value
temporary = settings_path.with_suffix('.lifemate-restore-tmp')
fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
             stat.S_IMODE(settings_path.stat().st_mode))
with os.fdopen(fd, 'w') as stream:
    stream.write(json.dumps(settings, indent=2) + '\n')
os.replace(temporary, settings_path)
subprocess.run(['docker', 'desktop', 'start', '--timeout', '45'], check=True)
adjustment['restored_at'] = datetime.datetime.now().astimezone().isoformat()
(root / 'cpu3-vm-memory-adjustment.json').write_text(json.dumps(adjustment, indent=2) + '\n')
for script in ('export-solution1.py', 'handoff-solution1.py', 'cleanup-solution1-weights.py'):
    subprocess.run([sys.executable, 'work/v22b/' + script], check=True)
state = Path('outputs/handoff/v22/B-NOW.md')
lines = state.read_text().splitlines()
lines[1] = 'Running: none; GPU account probe and Solution1 image smoke/export are complete.'
lines[2] = 'Next: user uploads verified Solution1; retain tar; reassess selection14Nov20:00 and final selection per B8.'
lines[-1] = 'Updated: ' + datetime.datetime.now().astimezone().isoformat()
state.write_text('\n'.join(lines) + '\n')
print(json.dumps({'status': 'READY_FOR_USER_UPLOAD', 'B7_done': True,
                  'docker_resources_restored': True, 'downloaded_weights_cleaned': True}), flush=True)

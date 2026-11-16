"""Temporarily size an idle Docker VM for the real S1 CPU smoke."""

import argparse
import json
import os
import stat
import subprocess
from datetime import datetime
from pathlib import Path

from autopilot_state import locked
from lifemate.run_io import atomic_json


def load(path):
    return json.loads(Path(path).read_text())


def now():
    return datetime.now().astimezone()

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('action', choices=['prepare', 'restore'])
args = parser.parse_args()
root = Path('outputs/release/v27-s1b')
receipt = root / 'cpu3-vm-memory-adjustment.json'
settings_path = Path.home() / 'Library/Group Containers/group.com.docker/settings-store.json'
target = {'MemoryMiB': 32768, 'SwapMiB': 8192}
if args.action == 'prepare':
    host_bytes = int(subprocess.check_output(['sysctl', '-n', 'hw.memsize'], text=True))
    assert host_bytes >= (target['MemoryMiB'] + 4096) * 2**20, 'Keep at least4GiB for the host'
assert not Path('outputs/handoff/mac-model.lockdir').exists(), 'Preserve an active Mac model'
assert not subprocess.check_output(['docker', 'ps', '-q'], text=True).strip(), 'Preserve active containers'

with locked(receipt):
    settings = load(settings_path)
    if args.action == 'prepare':
        assert not receipt.exists(), 'Resume an existing VM change explicitly; do not overwrite it'
        assert load(root / 'image-receipt.json')['image_id']
        record = {'time': now().isoformat(), 'purpose': 'S1b real CPU3 smoke only',
                  'old': {key: settings.get(key) for key in target}, 'new': target,
                  'restore_after_cpu_smoke': True, 'status': 'PREPARED_NOT_APPLIED'}
        atomic_json(receipt, record)
        expected, desired = record['old'], target
    else:
        record = load(receipt)
        assert record['new'] == target and not record.get('restored_at')
        expected, desired = target, record['old']
    assert all(settings.get(key) == value for key, value in expected.items()), 'Concurrent VM change'
    subprocess.run(['docker', 'desktop', 'stop', '--timeout', '45'], check=True)
    settings = load(settings_path)
    assert all(settings.get(key) == value for key, value in expected.items()), 'Preserve changed settings'
    for key, value in desired.items():
        if value is None:
            settings.pop(key, None)
        else:
            settings[key] = value
    temporary = settings_path.with_suffix('.lifemate-v27-s1b-cpu3-tmp')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                 stat.S_IMODE(settings_path.stat().st_mode))
    with os.fdopen(fd, 'w') as stream:
        stream.write(json.dumps(settings, indent=2) + '\n')
    os.replace(temporary, settings_path)
    record.update(status='SETTINGS_WRITTEN_RESTART_PENDING', last_action=args.action,
                  settings_written_at=now().isoformat())
    atomic_json(receipt, record)
    subprocess.run(['docker', 'desktop', 'start', '--timeout', '45'], check=True)
    info = json.loads(subprocess.check_output(['docker', 'info', '--format', '{{json .}}'], text=True))
    actual_mib = info['MemTotal'] / 2**20
    assert abs(actual_mib - desired['MemoryMiB']) < 1024
    if args.action == 'prepare':
        image_id = load(root / 'image-receipt.json')['image_id']
        probe = "print(next(int(s.split()[1])/1024 for s in open('/proc/meminfo') if s.startswith('SwapTotal:')))"
        observed_swap = float(subprocess.check_output(
            ['docker', 'run', '--rm', '--network', 'none', '--platform', 'linux/amd64',
             image_id, 'python', '-c', probe], text=True).splitlines()[-1])
        assert abs(observed_swap - target['SwapMiB']) < 1, 'Verify live8GiB swap before model loading'
        record['live_swap_mib'] = observed_swap
    record.update(status='APPLIED' if args.action == 'prepare' else 'RESTORED',
                  live_memory_mib=actual_mib, live_verified_at=now().isoformat())
    if args.action == 'restore':
        record['restored_at'] = now().isoformat()
    atomic_json(receipt, record)
print(json.dumps({'status': record['status'], 'live_memory_mib': actual_mib}))

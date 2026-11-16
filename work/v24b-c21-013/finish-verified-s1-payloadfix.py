"""Resume after an exact missing-file image repair; preserve prior qualification."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, locked, now, sha

ROOT = Path('outputs/release/v24-solution1-c21-013')
SOURCE = '2eba07d51ea6ad5e8528e99ea52b01b37bf7e0ba'
prior = load(ROOT / 'image-payload-repair/attempt1/finish-watch.json')
names = ['runtime', 'vm_prepare', 'smoke', 'vm_restore', 'export', 'handoff']
commands = {name: [sys.executable, *prior['commands'][name][1:]] for name in names}
receipt = ROOT / 'finish-watch.json'
image = load(ROOT / 'image-receipt.json')
checked = load(ROOT / 'image-payload-repair/image-payload-validation.json')
release = load(ROOT / 'context/release.json')
parity = load(ROOT / 'parity.json')
assert release['source_commit'] == parity['source_commit'] == SOURCE
assert release['status'] == 'sealed' and parity['status'] == 'PASS'
assert parity['p50']['identical'] == 634 and not parity['p50']['differences']
assert parity['p30']['production_evidence_pass'] and not parity['p30']['unexpected']
assert parity['notebook']['predictions_identical'] == 317
assert checked['status'] == 'PASS' and checked['image_id'] == image['image_id']
assert sha(ROOT / 'context/release.json') == checked['release_sha256'] == image['release_sha256']
assert load(ROOT / 'image-payload-repair/attempt1/cpu3-vm-memory-adjustment.json')['status'] == 'RESTORED'
assert not (BUS / 'v24B-B11.done').exists()
assert not any((ROOT / name).exists() for name in ['cpu3-receipt.json', 'archive-receipt.json',
                                                'cpu3-vm-memory-adjustment.json', 'final-runtime-validation.json'])
with locked(receipt):
    assert not receipt.exists(), 'Inspect any existing continuation before resuming'
    record = {'time': now().isoformat(), 'pid': os.getpid(), 'status': 'RESUMING_VERIFIED_IMAGE',
              'source_commit': SOURCE, 'image_id': image['image_id'],
              'release_sha256': image['release_sha256'], 'parity_sha256': sha(ROOT / 'parity.json'),
              'commands': commands, 'new_gpu_launches': False, 'source_changes': False,
              'gate_changes': False, 'completed': [],
              'operation_sha256': {cmd[1]: prior['operation_sha256'][cmd[1]] for cmd in commands.values()},
              'preserved_prior_receipt': str(ROOT / 'image-payload-repair/attempt1/finish-watch.json')}
    assert all(sha(path) == pin for path, pin in record['operation_sha256'].items())
    atomic_json(receipt, record)


def publish(status, **values):
    record.update(status=status, checked_at=now().isoformat(), **values)
    atomic_json(receipt, record)
    with locked(BUS / 'B-NOW.md'):
        path = BUS / 'B-NOW.md'
        lines = path.read_text().splitlines()
        lines[3] = 'Current action: S1 continuation ' + status + ';see corrected-root finish-watch.json;all original gates remain.'
        lines[-1] = 'Updated: ' + record['checked_at']
        path.write_text('\n'.join(lines) + '\n')
    print(json.dumps({'time': record['checked_at'], 'status': status, **values}), flush=True)


def run(name):
    command = commands[name]
    assert sha(command[1]) == record['operation_sha256'][command[1]]
    assert sha(ROOT / 'context/release.json') == record['release_sha256']
    assert sha(ROOT / 'parity.json') == record['parity_sha256']
    if name == 'export':
        assert shutil.disk_usage(ROOT).free / 2**30 >= 95
    publish('RUNNING_' + name.upper())
    with (ROOT / ('finish-' + name + '.log')).open('x') as log:
        subprocess.run(command, env=dict(os.environ, PYTHONPATH='work/v24b:scripts:src'),
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    record['completed'].append(name)
    atomic_json(receipt, record)


try:
    run('runtime')
    try:
        run('vm_prepare')
        run('smoke')
    finally:
        vm_path = ROOT / 'cpu3-vm-memory-adjustment.json'
        if vm_path.exists() and not load(vm_path).get('restored_at'):
            run('vm_restore')
    run('export')
    run('handoff')
    ready = load(ROOT / 's1-ready-receipt.json')
    assert ready['status'] == 'SEALED_VERIFIED_AWAITING_C_GO'
    assert ready['image_id'] == image['image_id'] and ready['source_commit'] == SOURCE
    publish('SEALED_VERIFIED_AWAITING_C_GO', ready_receipt=str(ROOT / 's1-ready-receipt.json'),
            archive_sha256=ready['sha256'], archive_md5=ready['md5'])
except BaseException as error:
    publish('STOPPED_NEEDS_REVIEW', error_type=type(error).__name__, error=str(error))
    raise

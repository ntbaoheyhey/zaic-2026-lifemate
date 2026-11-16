"""Continue the existing S1 runbook after immutable GPU collection; no launches."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, locked, now, sha

ROOT = Path('outputs/release/v24-solution1-c21-013')
SOURCE = '2eba07d51ea6ad5e8528e99ea52b01b37bf7e0ba'
PAIRS = ['v24b-s1-c21-013-paired-p0-01', 'v24b-s1-c21-013-paired-p1-02']
NOTEBOOK = 'v24b-s1-c21-013-notebook-p0-01'
PYTHON = sys.executable
OPS = 'work/v24b-c21-013/'
COMMANDS = [
    ('review', [PYTHON, 'work/v24b/review-s1-parity.py', '--release-root', str(ROOT),
                '--p50', *PAIRS, '--p30', *PAIRS, '--notebook', NOTEBOOK]),
    ('seal', [PYTHON, 'scripts/v24_release_seal.py', '--release', str(ROOT / 'context'),
              '--qualified-release', 'outputs/kaggle/' + PAIRS[0] + '/collected/p50/qualified-release.json',
              '--parity', str(ROOT / 'parity.json')]),
    ('build', [PYTHON, OPS + 'build-solution1.py']),
    ('runtime', [PYTHON, OPS + 'check-final-runtime.py']),
    ('vm_prepare', [PYTHON, OPS + 'smoke-vm-resources.py', 'prepare']),
    ('smoke', [PYTHON, OPS + 'smoke-solution1.py']),
    ('vm_restore', [PYTHON, OPS + 'smoke-vm-resources.py', 'restore']),
    ('export', [PYTHON, OPS + 'export-solution1.py']),
    ('handoff', [PYTHON, OPS + 'finalize-s1-handoff.py']),
]

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--plan', action='store_true')
args = parser.parse_args()
if args.plan:
    print(json.dumps(dict(COMMANDS), indent=2))
    raise SystemExit

receipt = ROOT / 'finish-watch.json'
assert load(ROOT / 'source-correction.json')['source_commit'] == SOURCE
assert load(ROOT / 'context/release.json')['source_commit'] == SOURCE
assert not (ROOT / 'parity.json').exists(), 'Review existing evidence before any restart'
assert not (ROOT / 'image-receipt.json').exists(), 'Preserve the existing build'
assert not (ROOT / 'cpu3-vm-memory-adjustment.json').exists()
with locked(receipt):
    assert not receipt.exists(), 'Diagnose the prior driver; never restart it blindly'
    record = {'time': now().isoformat(), 'pid': os.getpid(), 'source_commit': SOURCE,
              'status': 'WAITING_FOR_CORRECTED_COLLECTION', 'jobs': PAIRS + [NOTEBOOK],
              'new_gpu_launches': False, 'source_changes': False, 'gate_changes': False,
              'commands': dict(COMMANDS),
              'operation_sha256': {cmd[1]: sha(cmd[1]) for _, cmd in COMMANDS}}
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
    command = dict(COMMANDS)[name]
    assert sha(command[1]) == record['operation_sha256'][command[1]], 'Operation changed while waiting'
    if name in {'build', 'export'}:
        assert shutil.disk_usage(ROOT).free / 2**30 >= 95, 'Preserve 80GiB disk floor and working margin'
    publish('RUNNING_' + name.upper())
    log_path = ROOT / ('finish-' + name + '.log')
    with log_path.open('x') as log:
        subprocess.run(command, env=dict(os.environ, PYTHONPATH='work/v24b:scripts:src'),
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    record.setdefault('completed', []).append(name)
    atomic_json(receipt, record)


try:
    publish('WAITING_FOR_CORRECTED_COLLECTION')
    started = time.monotonic()
    while True:
        assert time.monotonic() - started < 8 * 3600, 'Bounded GPU wait expired'
        collected = [Path('outputs/kaggle') / job / 'collected/collection.json'
                     for job in PAIRS + [NOTEBOOK]]
        if all(path.exists() for path in collected):
            for path in collected:
                result = load(path)
                assert result['source_commit'] == SOURCE
                assert result['status'] == 'COMPLETE_COMPARISON_PENDING'
            break
        watcher = load(ROOT / 'qualification-watch.json')
        assert watcher['status'] == 'RUNNING', 'Collector stopped; inspect its preserved receipt'
        os.kill(watcher['pid'], 0)
        record['checked_at'] = now().isoformat()
        atomic_json(receipt, record)
        time.sleep(55)
    run('review')
    parity = load(ROOT / 'parity.json')
    assert parity['status'] == 'PASS' and parity['source_commit'] == SOURCE
    assert parity['p50']['identical'] == 634 and not parity['p50']['differences']
    assert parity['notebook']['predictions_identical'] == 317
    publish('FULL634_PARITY_PASS', p50_differences=0,
            p30_prefixes=len(parity['p30']['deadline_prefixes']))
    run('seal')
    run('build')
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
    assert ready['source_commit'] == SOURCE
    assert ready['status'] == 'SEALED_VERIFIED_AWAITING_C_GO'
    publish('SEALED_VERIFIED_AWAITING_C_GO', ready_receipt=str(ROOT / 's1-ready-receipt.json'),
            archive_sha256=ready['sha256'], archive_md5=ready['md5'])
except BaseException as error:
    publish('STOPPED_NEEDS_REVIEW', error_type=type(error).__name__, error=str(error))
    raise

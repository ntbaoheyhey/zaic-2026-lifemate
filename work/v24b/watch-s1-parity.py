"""Collect the already-launched frozen parity jobs in this active session."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, locked, now

root = Path('outputs/release/v24-solution1')
record_path = root / 'parity-watch.json'
jobs = ['v24b-s1-p30-p0-01', 'v24b-s1-notebook-p0-01', 'v24b-s1-p50-p1-02']
env = dict(os.environ, PYTHONPATH='work/v24b:scripts:src')
terminal = {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}


def command(script, *args):
    subprocess.run([sys.executable, 'work/v24b/' + script, *args], env=env, check=True)


with locked(record_path):
    if record_path.exists():
        old = load(record_path)
        if old.get('status') == 'RUNNING':
            try:
                os.kill(old['pid'], 0)
            except ProcessLookupError:
                pass
            else:
                raise RuntimeError('Another parity collector is alive')
    record = {'pid': os.getpid(), 'time': now().isoformat(), 'status': 'RUNNING',
              'jobs': jobs, 'new_launches': False, 'source_changes': False}
    atomic_json(record_path, record)
    with locked(BUS / 'B-NOW.md'):
        p = BUS / 'B-NOW.md'
        lines = p.read_text().splitlines()
        lines[3] = 'Current action: parity watcher owns collection; check parity-watch.json PID before any manual collection.'
        lines[-1] = 'Updated: ' + now().isoformat()
        p.write_text('\n'.join(lines) + '\n')
    started = time.monotonic()
    try:
        while True:
            assert time.monotonic() - started < 5 * 3600, 'Bounded parity watch expired'
            command('monitor.py')
            claims = {c['job']: c for c in load('outputs/handoff/kaggle-claims.json')['claims']}
            for job in jobs:
                out = Path('outputs/kaggle') / job / 'collected'
                if not (out / 'collection.json').exists() and claims[job].get('last_remote_status') in terminal:
                    command('collect-s1-phase.py', '--job', job)
            shard0 = root / 'parity-evidence/v24b-s1-p30-p0-01-review.json'
            if Path('outputs/kaggle/v24b-s1-p30-p0-01/collected/collection.json').exists():
                if not shard0.exists():
                    command('review-s1-production-shard.py', '--p50', 'v24b-s1-p50-p0-01',
                            '--p30', 'v24b-s1-p30-p0-01')
                if not load(shard0)['production_evidence_pass']:
                    record['unresolved_review'] = str(shard0)
                    record['seal_allowed'] = False
            if all((Path('outputs/kaggle') / job / 'collected/collection.json').exists() for job in jobs):
                assert not (root / 'parity.json').exists(), 'Preserve existing full parity report'
                command('review-s1-parity.py', '--p50', 'v24b-s1-p50-p0-01', 'v24b-s1-p50-p1-02',
                        '--p30', 'v24b-s1-p30-p0-01', 'v24b-s1-p30-p1-01',
                        '--notebook', 'v24b-s1-notebook-p0-01')
                assert load(root / 'parity.json')['status'] == 'PASS', 'Full parity needs investigation'
                record.update(status='PARITY_PASS_AWAITING_IMAGE', finished_at=now().isoformat())
                break
            record['checked_at'] = now().isoformat()
            atomic_json(record_path, record)
            for _ in range(3):
                time.sleep(40)
    except BaseException as error:
        record.update(status='STOPPED_NEEDS_REVIEW', finished_at=now().isoformat(),
                      error_type=type(error).__name__, error=str(error))
        raise
    finally:
        atomic_json(record_path, record)
        print(json.dumps(record), flush=True)

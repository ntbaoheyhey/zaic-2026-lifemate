"""Trim already-free Docker VM blocks once; preserve every image and archive."""
import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
folder = root / 'work/v27/c720-docker-reclaim-v279'
pin = 'sha256:8b26e45c51632fd78131f3bddca76122bebc1dd8376f16dd26f769c7f33121fd'
image = 'docker/desktop-reclaim-space@' + pin
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
load = lambda p: json.loads(p.read_text())
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
def cmd(args):
    return subprocess.check_output(args, text=True, timeout=45)
def snapshot():
    ids = sorted(set(cmd(['docker', 'image', 'ls', '-q', '--no-trunc']).splitlines()))
    images = json.loads(cmd(['docker', 'image', 'inspect', *ids]))
    result = {'time': now(), 'free_bytes': shutil.disk_usage(root).free,
              'images': {i['Id']: {'RepoTags': sorted(i.get('RepoTags') or []), 'RootFS': i['RootFS'], 'Size': i['Size']} for i in images},
              'running_containers': cmd(['docker', 'ps', '-q']).splitlines(), 'archives': {}}
    for path in sorted((root / 'outputs/release').rglob('*.tar.gz')):
        s = path.stat()
        result['archives'][str(path.relative_to(root))] = {k: getattr(s, k) for k in ('st_ino', 'st_size', 'st_mtime_ns')}
    raw = Path('/Users/bao/Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw').stat()
    result['docker_raw_allocated_bytes'] = raw.st_blocks * 512
    return result
def write(name, value):
    p = folder / name
    with p.open('x') as f:
        json.dump(value, f, indent=2)
        f.write('\n')
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('mode', choices=['prepare', 'execute'])
mode = parser.parse_args().mode
command = ['docker', 'run', '--rm', '--network', 'none', '--privileged', '--pid=host', image]
if mode == 'prepare':
    assert not folder.exists()
    folder.mkdir()
    before = snapshot()
    assert not before['running_containers'] and before['free_bytes'] > 80 * 2**30
    assert not (root / 'outputs/handoff/mac-model.lockdir').exists()
    write('before.json', before)
    write('helper-inspect.json', json.loads(cmd(['docker', 'image', 'inspect', image])))
    write('plan.json', {'time': now(), 'command': command, 'helper_digest': pin,
                        'before_sha256': sha(folder / 'before.json'), 'helper_inspect_sha256': sha(folder / 'helper-inspect.json'),
                        'official_doc': 'work/v27/docs/docker-mac-disk-c720.html',
                        'official_doc_sha256': sha(root / 'work/v27/docs/docker-mac-disk-c720.html'),
                        'purpose': 'Discard already-unused Docker VM filesystem blocks; no files/images removed.'})
    print(json.dumps({'status': 'PLAN_READY_FOR_SEPARATE_CHECK', 'before_free_gib': before['free_bytes'] / 2**30}))
else:
    plan = load(folder / 'plan.json')
    check = load(folder / 'plan-check.json')
    assert check['verdict'] == 'GO' and check['separate_checker']
    assert check['plan_sha256'] == sha(folder / 'plan.json') and plan['command'] == command
    assert not (folder / 'started.json').exists()
    before = snapshot()
    expected = load(folder / 'before.json')
    assert before['images'] == expected['images'] and before['archives'] == expected['archives']
    assert not before['running_containers'] and not (root / 'outputs/handoff/mac-model.lockdir').exists()
    lock = root / 'outputs/handoff/disk-cleanup.lockdir'
    lock.mkdir()
    try:
        write('started.json', {'time': now(), 'command': command, 'plan_sha256': sha(folder / 'plan.json')})
        with (folder / 'execution.log').open('x') as log:
            proc = subprocess.run(command, check=False, text=True, stdout=log, stderr=subprocess.STDOUT, timeout=55)
        after = snapshot()
        write('after.json', after)
        write('execution.json', {'time': now(), 'returncode': proc.returncode,
                                 'command': command, 'plan_sha256': sha(folder / 'plan.json'),
                                 'log_sha256': sha(folder / 'execution.log'), 'after_sha256': sha(folder / 'after.json')})
        print(json.dumps({'returncode': proc.returncode, 'free_gib': after['free_bytes'] / 2**30,
                          'free_delta_gib': (after['free_bytes'] - before['free_bytes']) / 2**30}))
        assert proc.returncode == 0
    finally:
        lock.rmdir()

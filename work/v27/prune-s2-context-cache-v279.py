"""Remove only the finished S2 build's reclaimable private local context cache."""
import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checker', action='store_true')
args = parser.parse_args()
target = repo / 'work/v27/s2-context-cache-prune-v279'
cache_id = 'w2vinj4hdsvdrkdltsslx7yqe'
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
now = lambda: datetime.now().astimezone().isoformat()
def command(*args):
    return subprocess.check_output(['docker', *args], text=True, timeout=120)
def protected():
    images = [json.loads(line) for line in command('image', 'ls', '--no-trunc', '--format', 'json').splitlines()]
    mapping = {row['Repository'] + ':' + row['Tag']: row['ID'] for row in images}
    manifests = {str(path.relative_to(repo)): sha(path) for path in (repo / 'outputs/release').glob('*/context*/release.json')}
    archives = {}
    for path in (repo / 'outputs/release').rglob('*.tar.gz'):
        stat = path.stat()
        archives[str(path.relative_to(repo))] = [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns]
    return {'images': mapping, 'manifests': manifests, 'archives': archives}
def candidates():
    return [json.loads(line) for line in command('buildx', 'du', '--filter', 'id=' + cache_id, '--format', 'json').splitlines()]
assert not command('ps', '-q').strip()
assert not (repo / 'outputs/handoff/mac-model.lockdir').exists()
image = load(repo / 'outputs/release/v26-s2-pre/final-build-v279/image.json')
assert image['status'] == 'SEALED_IMAGE_BUILT_K1_PASS'
if args.checker:
    before = load(target / 'before.json')
    result = load(target / 'result.json')
    assert not candidates()
    assert protected() == before['protected'] == result['protected_after']
    report = {'time': now(), 'verdict': 'GO', 'separate_checker': True,
        'scope': 'Only finished-build local context cache removed; all17 image tags/IDs, manifests and archive identities unchanged. No ship approval.',
        'cache_id': cache_id, 'before_sha256': sha(target / 'before.json'),
        'result_sha256': sha(target / 'result.json'), 'images_preserved': len(before['protected']['images']),
        'free_gib_now': shutil.disk_usage(repo).free / 2**30, 'image_approved': False}
    path = repo / 'outputs/handoff/v22/C/v27C-S2-context-cache-prune-v279.json'
    with path.open('x') as stream:
        json.dump(report, stream, indent=2); stream.write('\n')
    print(json.dumps(report))
else:
    cache = candidates()
    assert len(cache) == 1 and cache[0]['ID'] == cache_id
    assert cache[0]['Reclaimable'] and not cache[0]['Shared'] and cache[0]['Type'] == 'source.local'
    target.mkdir()
    before = {'time': now(), 'cache': cache, 'protected': protected(), 'free_bytes': shutil.disk_usage(repo).free}
    (target / 'before.json').write_text(json.dumps(before, indent=2) + '\n')
    with (target / 'prune.log').open('x') as log:
        subprocess.run(['docker', 'buildx', 'prune', '--force', '--filter', 'id=' + cache_id,
                        '--filter', 'type=source.local', '--reserved-space', '0'],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    assert not candidates()
    after = protected()
    assert after == before['protected']
    free = shutil.disk_usage(repo).free
    result = {'time': now(), 'status': 'EXACT_CONTEXT_CACHE_REMOVED', 'cache_id': cache_id,
        'protected_after': after, 'free_after_bytes': free,
        'observed_free_delta_bytes': free - before['free_bytes'], 'image_approved': False}
    (target / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'free_gib': free / 2**30,
                      'observed_freed_gib': result['observed_free_delta_bytes'] / 2**30}))

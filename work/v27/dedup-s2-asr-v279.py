"""Share the separately downloaded S2 ASR storage with unchanged canonical S3."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
dest = repo / 'work/v27/s2-asr-dedup-v279-attempt02'
pin = '742ac441db0460e21715b5590a45bfc03087c6587fed1a8012373d49f8532db6'
contexts = [repo / 'outputs/release' / rel for rel in (
    'v26-s2-pre/context-v279', 'v26-s2-pre/weights-export-context',
    'v26-s2-pre/rehearsal/b22-real-code-s1-to-f4/context',
    'v26-s2-pre/rehearsal/b22-s1-to-f4/context')]
canonical = repo / 'outputs/release/v27-s3/context-v278'
suffix = Path('package/models/asr/model.safetensors')
src = canonical / suffix
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
keys = ('st_dev', 'st_ino', 'st_size', 'st_mode', 'st_uid', 'st_gid', 'st_mtime_ns')
def stats(path):
    return {key: getattr(path.stat(), key) for key in keys}
def save(path, data):
    with path.open('x') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')
def docker(args):
    return subprocess.check_output(['docker'] + args, text=True, timeout=60)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--execute', action='store_true')
args = parser.parse_args()
lock = repo / 'outputs/handoff/disk-cleanup.lockdir'
assert not lock.exists() and not (repo / 'outputs/handoff/mac-model.lockdir').exists()
assert not docker(['ps', '-q']).strip()
assert not (repo / 'outputs/release/v26-s2-pre/final-build-v279').exists()
if not args.execute:
    dest.mkdir()
    rows = []
    for context in contexts:
        target = context / suffix
        assert load(context / 'release.json')['models']['asr']['files_sha256']['model.safetensors'] == pin
        assert not target.is_symlink() and not src.is_symlink()
        assert target.stat().st_nlink == 4
        assert not subprocess.check_output(['xattr', str(target)], text=True, timeout=10).strip()
        assert not subprocess.check_output(['xattr', str(src)], text=True, timeout=10).strip()
        assert all(getattr(target.stat(), key) == getattr(src.stat(), key) for key in ('st_dev', 'st_size', 'st_mode', 'st_uid', 'st_gid'))
        rows.append({'target': str(target.relative_to(repo)), 'stat': stats(target)})
    assert len({row['stat']['st_ino'] for row in rows}) == 1
    assert rows[0]['stat']['st_ino'] != src.stat().st_ino
    images = [json.loads(row) for row in docker(['image', 'ls', '--no-trunc', '--format', 'json']).splitlines()]
    plan = {'time': now(), 'status': 'EXACT_S2_ASR_PLAN', 'source': str(src.relative_to(repo)),
            'source_stat': stats(src), 'sha256': pin, 'targets': rows,
            'manifests': {str((ctx / 'release.json').relative_to(repo)): sha(ctx / 'release.json') for ctx in contexts + [canonical]},
            'images': {row['Repository'] + ':' + row['Tag']: row['ID'] for row in images if row['Repository'] != '<none>'},
            'archives': {str(path.relative_to(repo)): stats(path) for path in (repo / 'outputs/release').rglob('*.tar.gz')},
            'metadata_change': 'S2 ASR mtime becomes canonical S3 mtime; all content, modes, xattrs and all S3 metadata except link count remain unchanged.',
            'documentation': 'https://docs.docker.com/build/cache/invalidation/',
            'removed_artifact_paths': []}
    save(dest / 'plan.json', plan)
    print(json.dumps({'status': plan['status'], 'targets': len(rows)}))
    raise SystemExit
plan = load(dest / 'plan.json')
review = load(dest / 'precheck.json')
assert review['verdict'] == 'GO' and review['separate_checker']
assert review['plan_sha256'] == sha(dest / 'plan.json')
assert 0 <= (datetime.fromisoformat(now()) - datetime.fromisoformat(review['time'])).total_seconds() < 600
assert not (dest / 'started.json').exists(), 'Never repeat a started operation'
assert stats(src) == plan['source_stat']
paths = [src] + [repo / row['target'] for row in plan['targets']]
opened = subprocess.run(['lsof', '-F', 'pfn', '--', *map(str, paths)], capture_output=True, text=True, timeout=30)
save(dest / 'open-handles.json', {'time': now(), 'returncode': opened.returncode, 'stdout': opened.stdout, 'stderr': opened.stderr})
assert opened.returncode == 1 and not opened.stdout and not opened.stderr
lock.mkdir()
try:
    save(lock / 'owner.json', {'time': now(), 'lane': 'A', 'pid': os.getpid(), 'operation': str(dest.relative_to(repo))})
    assert not (repo / 'outputs/handoff/mac-model.lockdir').exists()
    before = shutil.disk_usage(repo).free
    save(dest / 'started.json', {'time': now(), 'plan_sha256': sha(dest / 'plan.json'), 'free_bytes': before})
    for index, row in enumerate(plan['targets']):
        target = repo / row['target']
        assert stats(target) == row['stat'] and stats(src) == plan['source_stat']
        tmp = target.with_name(target.name + '.v279-dedup-tmp')
        assert not tmp.exists()
        os.link(src, tmp)
        os.replace(tmp, target)
        assert target.stat().st_ino == src.stat().st_ino
        save(dest / ('step-' + str(index) + '.json'), {'time': now(), 'target': row['target'], 'post_stat': stats(target)})
finally:
    (lock / 'owner.json').unlink(missing_ok=True)
    lock.rmdir()
after = shutil.disk_usage(repo).free
report = {'time': now(), 'status': 'APPLIED_POSTCHECK_PENDING', 'plan_sha256': sha(dest / 'plan.json'),
          'free_before_bytes': before, 'free_after_bytes': after, 'observed_free_delta_bytes': after - before,
          'removed_artifact_paths': [], 'Docker_mutated': False, 'in_place_model_writes': False,
          'restore': 'Copy the canonical same-hash ASR to independent sibling files, restore old per-target mtime from the plan, atomically replace and rehash. All original content remains at every target path.'}
save(dest / 'execution.json', report)
print(json.dumps({'status': report['status'], 'observed_free_delta_gib': (after - before) / 2**30, 'free_gib': after / 2**30}))

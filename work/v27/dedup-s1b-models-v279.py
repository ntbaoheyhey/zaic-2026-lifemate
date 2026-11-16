"""Plan or apply byte-identical storage sharing for four retained S1b model files."""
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
dest = repo / 'work/v27/s1b-model-dedup-v279'
source = repo / 'outputs/release/v24-solution1-c21-013/context'
target = repo / 'outputs/release/v27-s1b/context'
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()

def stats(path):
    s = path.stat()
    return {key: getattr(s, key) for key in ('st_dev', 'st_ino', 'st_size', 'st_mode', 'st_uid', 'st_gid', 'st_mtime_ns', 'st_nlink')}

def docker(args):
    return subprocess.check_output(['docker'] + args, text=True, timeout=60)

def save(path, data):
    with path.open('x') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--execute', action='store_true')
args = parser.parse_args()
assert not (repo / 'outputs/handoff/mac-model.lockdir').exists()
assert not (repo / 'outputs/handoff/disk-cleanup.lockdir').exists()
assert not docker(['ps', '-q']).strip(), 'Docker must be idle'

if not args.execute:
    dest.mkdir()
    a, b = load(source / 'release.json'), load(target / 'release.json')
    assert a['models'] == b['models']
    entries = []
    for role, model in b['models'].items():
        for name, pin in model['files_sha256'].items():
            rel = Path('package/models') / role / name
            src, dst = source / rel, target / rel
            if dst.stat().st_size < 100_000_000:
                continue
            assert not src.is_symlink() and not dst.is_symlink()
            before, canonical = stats(dst), stats(src)
            assert before['st_ino'] != canonical['st_ino'] and before['st_nlink'] == 1
            assert all(before[key] == canonical[key] for key in ('st_dev', 'st_size', 'st_mode', 'st_uid', 'st_gid', 'st_mtime_ns'))
            entries.append({'source': str(src.relative_to(repo)), 'target': str(dst.relative_to(repo)),
                            'sha256': pin, 'source_stat': canonical, 'target_stat': before})
    assert len(entries) == 4
    images = [json.loads(row) for row in docker(['image', 'ls', '--no-trunc', '--format', 'json']).splitlines()]
    image_pins = {row['Repository'] + ':' + row['Tag']: row['ID'] for row in images if row['Repository'] != '<none>'}
    archives = {str(path.relative_to(repo)): stats(path) for path in (repo / 'outputs/release').rglob('*.tar.gz')}
    plan = {'time': now(), 'status': 'EXACT_FOUR_FILE_PLAN_NOT_AUTHORIZED', 'entries': entries,
            'manifests': {str(path.relative_to(repo)): sha(path) for path in (source / 'release.json', target / 'release.json')},
            'protected_images': image_pins, 'protected_archives': archives,
            'all_artifact_paths_preserved': True, 'in_place_model_writes': False}
    save(dest / 'plan.json', plan)
    print(json.dumps({'status': plan['status'], 'files': len(entries), 'plan': str((dest / 'plan.json').relative_to(repo))}))
    raise SystemExit

plan = load(dest / 'plan.json')
review = load(dest / 'precheck.json')
assert review['verdict'] == 'GO' and review['separate_checker']
assert review['plan_sha256'] == sha(dest / 'plan.json')
assert 0 <= (datetime.fromisoformat(now()) - datetime.fromisoformat(review['time'])).total_seconds() < 600
assert not (dest / 'execution.json').exists() and not (dest / 'started.json').exists(), 'Never blindly repeat storage mutations'
for item in plan['entries']:
    assert stats(repo / item['source']) == item['source_stat']
    assert stats(repo / item['target']) == item['target_stat']
for rel, pin in plan['manifests'].items():
    assert sha(repo / rel) == pin
lock = repo / 'outputs/handoff/disk-cleanup.lockdir'
lock.mkdir()
try:
    save(lock / 'owner.json', {'time': now(), 'lane': 'A', 'pid': os.getpid(), 'operation': str(dest.relative_to(repo))})
    assert not (repo / 'outputs/handoff/mac-model.lockdir').exists()
    before = shutil.disk_usage(repo).free
    save(dest / 'started.json', {'time': now(), 'plan_sha256': sha(dest / 'plan.json'), 'precheck_sha256': sha(dest / 'precheck.json'), 'free_bytes': before})
    completed = []
    for index, item in enumerate(plan['entries']):
        src, dst = repo / item['source'], repo / item['target']
        assert stats(src) == item['source_stat'] and stats(dst) == item['target_stat']
        tmp = dst.with_name(dst.name + '.v279-dedup-tmp')
        assert not tmp.exists()
        os.link(src, tmp)
        assert tmp.stat().st_ino == src.stat().st_ino
        os.replace(tmp, dst)
        assert dst.stat().st_ino == src.stat().st_ino
        record = {'time': now(), 'source': item['source'], 'target': item['target'], 'sha256': item['sha256'], 'post_stat': stats(dst)}
        save(dest / ('step-' + str(index) + '.json'), record)
        completed.append(record)
finally:
    (lock / 'owner.json').unlink(missing_ok=True)
    lock.rmdir()
after = shutil.disk_usage(repo).free
report = {'time': now(), 'status': 'APPLIED_POSTCHECK_PENDING', 'plan_sha256': sha(dest / 'plan.json'),
          'precheck_sha256': sha(dest / 'precheck.json'), 'steps': completed,
          'free_before_bytes': before, 'free_after_bytes': after, 'observed_free_delta_bytes': after - before,
          'removed_artifact_paths': [], 'Docker_mutated': False, 'in_place_model_writes': False,
          'restore': 'For an independent copy, copy the retained identical source to a sibling temporary file and atomically replace the target; rehash against this receipt. No artifact content was deleted.'}
save(dest / 'execution.json', report)
print(json.dumps({'status': report['status'], 'files': len(completed), 'observed_free_delta_gib': (after - before) / 2**30, 'free_gib': after / 2**30}))

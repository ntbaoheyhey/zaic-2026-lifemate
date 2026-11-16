"""Remove only the two exact failed tars explicitly approved by the user."""
import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
folder = root / 'work/v27/c720-approved-tar-cleanup-v279'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
def write(p, obj):
    with p.open('x') as f:
        json.dump(obj, f, indent=2)
        f.write('\n')
def images():
    ids = sorted(set(subprocess.check_output(['docker', 'image', 'ls', '-q', '--no-trunc'], text=True).splitlines()))
    entries = json.loads(subprocess.check_output(['docker', 'image', 'inspect', *ids], text=True))
    return {i['Id']: {'RepoTags': sorted(i.get('RepoTags') or []), 'RootFS': i['RootFS'], 'Size': i['Size']} for i in entries}
def idle(paths):
    assert not (root / 'outputs/handoff/mac-model.lockdir').exists()
    assert not subprocess.check_output(['docker', 'ps', '-q'], text=True).strip()
    opened = subprocess.run(['lsof', '-nP', '-F', 'pcfnati', '--', *[str(p) for p in paths]], capture_output=True, text=True, check=False)
    assert not opened.stderr, opened.stderr
    if opened.returncode == 1 and not opened.stdout:
        return {'closed': True, 'handles': [], 'capacity_may_be_deferred': False}
    assert opened.returncode == 0
    process = None
    handles = []
    for line in opened.stdout.splitlines():
        key, value = line[0], line[1:]
        if key == 'p':
            process = int(value)
            assert process == 67408, 'Unexpected open-file process'
        elif key == 'c':
            assert value == 'com.apple.Virtualization.Virtua'
        elif key == 'f':
            handles.append({'pid': process, 'fd': value})
        elif key in {'a', 't', 'i', 'n'}:
            handles[-1][key] = value
    assert handles
    by_path = {str(p): p for p in paths}
    for handle in handles:
        assert handle['a'] == 'r' and handle['t'] == 'REG', 'Writer or non-regular handle'
        assert handle['n'] in by_path and int(handle['i']) == by_path[handle['n']].stat().st_ino
    vm_root = Path.home() / 'Library/Application Support/Claude/vm_bundles/claudevm.bundle/rootfs.img'
    identity = subprocess.run(['lsof', '-nP', '-a', '-p', '67408', '-F', 'n', '--', str(vm_root)], capture_output=True, text=True, check=False)
    assert identity.returncode == 0 and not identity.stderr
    assert 'n' + str(vm_root) in identity.stdout.splitlines()
    return {'closed': False, 'handles': handles, 'capacity_may_be_deferred': True,
            'owner': 'Claude VM read-only handles; process left untouched',
            'semantics': 'unlink(2) retains bytes until all open references close'}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('mode', choices=['prepare', 'execute'])
mode = parser.parse_args().mode
review_path = root / 'work/v27/c720-storage-exception-review-v279.json'
review = load(review_path)
assert review['verdict'] == 'GO' and review['separate_checker']
expected_paths = [
    'outputs/release/v24-solution1-c21-013/zac2026_lifemate_v24_s1.tar.gz',
    'outputs/release/v27-s1b/zac2026_lifemate_v27_s1b.tar.gz']
assert [r['archive'] for r in review['archives']] == expected_paths
prior = load(root / 'work/v27/c720-docker-reclaim-v279/after.json')
paths = [root / p for p in expected_paths]
if mode == 'prepare':
    assert not folder.exists()
    open_file_observation = idle(paths)
    current_images = images()
    assert current_images == prior['images']
    entries = []
    for row, path in zip(review['archives'], paths, strict=True):
        stat = path.stat()
        expected = prior['archives'][row['archive']]
        assert not path.is_symlink()
        assert all(getattr(stat, k) == v for k, v in expected.items())
        assert stat.st_size == row['bytes']
        assert not path.with_name(path.name + '.DELETED.json').exists()
        entries.append({**row, 'stat': expected,
                        'restore': 'Export retained image ' + row['image_id'] + ' with docker image save and gzip. Original archive checksum is not guaranteed after reconstruction.'})
    folder.mkdir()
    approval = {'recorded_at': now(), 'source': 'Explicit user reply in current chat to request_user_input_async',
                'exact_answer': 'Cho phép xóa đúng2 tar lỗi (khuyến nghị)',
                'approved_paths': expected_paths, 'scope': 'Delete only these two failed portal tars; preserve all images, source, models, receipts and S2 tar.'}
    write(folder / 'approval.json', approval)
    write(folder / 'plan.json', {'time': now(), 'approval_sha256': sha(folder / 'approval.json'),
                                'review_sha256': sha(review_path), 'entries': entries,
                                'images_before': current_images, 'archives_before': prior['archives'],
                                'free_before_bytes': shutil.disk_usage(root).free,
                                'open_file_observation': open_file_observation})
    print(json.dumps({'status': 'USER_APPROVED_PLAN_READY_FOR_SEPARATE_CHECK', 'paths': expected_paths}))
else:
    plan = load(folder / 'plan.json')
    check = load(folder / 'plan-check.json')
    assert check['verdict'] == 'GO' and check['separate_checker'] and check['plan_sha256'] == sha(folder / 'plan.json')
    assert plan['approval_sha256'] == sha(folder / 'approval.json') and plan['review_sha256'] == sha(review_path)
    assert not (folder / 'started.json').exists()
    open_file_observation = idle(paths)
    assert images() == plan['images_before']
    for row in plan['entries']:
        path = root / row['archive']
        assert not path.is_symlink()
        assert all(getattr(path.stat(), k) == v for k, v in row['stat'].items())
    lock = root / 'outputs/handoff/disk-cleanup.lockdir'
    lock.mkdir()
    try:
        write(folder / 'started.json', {'time': now(), 'plan_sha256': sha(folder / 'plan.json')})
        for row in plan['entries']:
            path = root / row['archive']
            write(path.with_name(path.name + '.DELETED.json'), {
                'time': now(), 'path': row['archive'], 'bytes': row['bytes'], 'md5': row['md5'], 'sha256': row['sha256'],
                'image_id': row['image_id'], 'restore': row['restore'],
                'reason': 'User explicitly approved removing the two failed portal archives for c720 capacity.',
                'approval': str((folder / 'approval.json').relative_to(root)),
                'approval_sha256': sha(folder / 'approval.json'), 'plan_sha256': sha(folder / 'plan.json')})
        for path in paths:
            path.unlink()
        after = {'time': now(), 'removed': expected_paths, 'images_after': images(),
                 'free_after_bytes': shutil.disk_usage(root).free, 'plan_sha256': sha(folder / 'plan.json'),
                 'remaining_archives': {}, 'open_file_observation': open_file_observation,
                 'namespace_deletion_complete': True,
                 'capacity_reclamation_not_guaranteed': open_file_observation['capacity_may_be_deferred']}
        for name in plan['archives_before']:
            if name in expected_paths:
                continue
            stat = (root / name).stat()
            after['remaining_archives'][name] = {k: getattr(stat, k) for k in ('st_ino', 'st_size', 'st_mtime_ns')}
        write(folder / 'execution.json', after)
        print(json.dumps({'removed': len(expected_paths), 'free_gib': after['free_after_bytes'] / 2**30,
                          'observed_delta_gib': (after['free_after_bytes'] - plan['free_before_bytes']) / 2**30}))
    finally:
        lock.rmdir()

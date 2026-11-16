"""Check the explicit two-tar exception and preserved-state outcome independently."""
import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
folder = root / 'work/v27/c720-approved-tar-cleanup-v279'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('mode', choices=['plan', 'result'])
mode = parser.parse_args().mode
plan = load(folder / 'plan.json')
approval = load(folder / 'approval.json')
review = load(root / 'work/v27/c720-storage-exception-review-v279.json')
allowed = {
    'outputs/release/v24-solution1-c21-013/zac2026_lifemate_v24_s1.tar.gz',
    'outputs/release/v27-s1b/zac2026_lifemate_v27_s1b.tar.gz'}
assert approval['exact_answer'] == 'Cho phép xóa đúng2 tar lỗi (khuyến nghị)'
assert set(approval['approved_paths']) == allowed
assert {r['archive'] for r in plan['entries']} == allowed and len(plan['entries']) == 2
assert plan['approval_sha256'] == sha(folder / 'approval.json')
assert plan['review_sha256'] == sha(root / 'work/v27/c720-storage-exception-review-v279.json')
assert review['verdict'] == 'GO' and review['separate_checker']
observation = plan['open_file_observation']
if not observation['closed']:
    assert observation['capacity_may_be_deferred']
    assert observation['handles']
    for handle in observation['handles']:
        assert handle['pid'] == 67408 and handle['a'] == 'r' and handle['t'] == 'REG'
        relative = str(Path(handle['n']).relative_to(root))
        row = next(r for r in plan['entries'] if r['archive'] == relative)
        assert int(handle['i']) == row['stat']['st_ino']
for row in plan['entries']:
    observed = next(r for r in review['archives'] if r['archive'] == row['archive'])
    assert all(row[k] == observed[k] for k in observed)
    assert row['image_id'] in plan['images_before']
    if mode == 'plan':
        path = root / row['archive']
        assert not path.is_symlink() and path.is_file()
        assert all(getattr(path.stat(), k) == v for k, v in row['stat'].items())
    else:
        path = root / row['archive']
        assert not path.exists()
        tombstone = load(path.with_name(path.name + '.DELETED.json'))
        assert tombstone['path'] == row['archive'] and tombstone['plan_sha256'] == sha(folder / 'plan.json')
        assert all(tombstone[k] == row[k] for k in ('bytes', 'md5', 'sha256', 'image_id', 'restore'))
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO', 'separate_checker': True,
          'plan_sha256': sha(folder / 'plan.json'), 'user_approved': True,
          'scope': 'Exact user-approved two-file deletion only; no other cleanup or build approval.'}
if mode == 'result':
    ids = sorted(set(subprocess.check_output(['docker', 'image', 'ls', '-q', '--no-trunc'], text=True).splitlines()))
    images = json.loads(subprocess.check_output(['docker', 'image', 'inspect', *ids], text=True))
    current = {i['Id']: {'RepoTags': sorted(i.get('RepoTags') or []), 'RootFS': i['RootFS'], 'Size': i['Size']} for i in images}
    assert current == plan['images_before']
    assert not (root / 'outputs/handoff/disk-cleanup.lockdir').exists()
    for name, stat in plan['archives_before'].items():
        if name not in allowed:
            assert all(getattr((root / name).stat(), k) == v for k, v in stat.items())
    execution = load(folder / 'execution.json')
    assert set(execution['removed']) == allowed and execution['images_after'] == current
    assert execution['plan_sha256'] == sha(folder / 'plan.json')
    free = shutil.disk_usage(root).free
    report.update(removed=sorted(allowed), images_preserved=len(current), S2_archive_preserved=True,
                  free_gib=free / 2**30, observed_free_delta_gib=(free - plan['free_before_bytes']) / 2**30,
                  namespace_deletion_complete=True,
                  capacity_reclamation_not_guaranteed=execution['capacity_reclamation_not_guaranteed'])
target = folder / ('plan-check.json' if mode == 'plan' else 'result-check.json')
with target.open('x') as f:
    json.dump(report, f, indent=2)
    f.write('\n')
print(json.dumps(report))

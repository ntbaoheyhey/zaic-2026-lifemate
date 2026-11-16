"""Independently check all five affected release model manifests and invariants."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
dest = repo / 'work/v27/s2-asr-dedup-v279-attempt02'
load = lambda p: json.loads(p.read_text())
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--after', action='store_true')
args = parser.parse_args()
out = dest / ('postcheck.json' if args.after else 'precheck.json')
assert not out.exists()
plan = load(dest / 'plan.json')
assert len(plan['targets']) == 4 and len(plan['manifests']) == 5
hashes, checked = {}, []
for relative, pin in plan['manifests'].items():
    manifest = repo / relative
    assert digest(manifest) == pin
    for role, model in load(manifest)['models'].items():
        for name, expected in model['files_sha256'].items():
            path = manifest.parent / 'package/models' / role / name
            assert path.is_file() and not path.is_symlink()
            stat = path.stat()
            inode = (stat.st_dev, stat.st_ino)
            if inode not in hashes:
                hashes[inode] = digest(path)
            assert hashes[inode] == expected
            checked.append({'path': str(path.relative_to(repo)), 'sha256': expected})
assert len(checked) == 80
src = repo / plan['source']
assert all(getattr(src.stat(), key) == value for key, value in plan['source_stat'].items())
assert digest(src) == plan['sha256']
for row in plan['targets']:
    target = repo / row['target']
    expected = plan['source_stat'] if args.after else row['stat']
    assert all(getattr(target.stat(), key) == value for key, value in expected.items())
    assert not subprocess.check_output(['xattr', str(target)], text=True, timeout=10).strip()
    assert not subprocess.check_output(['xattr', str(src)], text=True, timeout=10).strip()
    if not args.after:
        assert target.stat().st_nlink == 4
for relative, stat in plan['archives'].items():
    assert all(getattr((repo / relative).stat(), key) == value for key, value in stat.items())
images = json.loads(subprocess.check_output(['docker', 'image', 'inspect', *plan['images']], text=True, timeout=60))
actual = {tag: row['Id'] for row in images for tag in row.get('RepoTags', [])}
assert all(actual[tag] == pin for tag, pin in plan['images'].items())
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'S2_ASR_STORAGE_POSTCHECK' if args.after else 'S2_ASR_STORAGE_PRECHECK',
          'separate_checker': True, 'plan_sha256': digest(dest / 'plan.json'),
          'checked_model_paths': checked, 'unique_inodes_rehashed': len(hashes),
          'protected_image_count': len(plan['images']), 'unchanged_archives': len(plan['archives']),
          'S3_canonical_metadata_unchanged_except_link_count': True,
          'free_gib': shutil.disk_usage(repo).free / 2**30, 'image_approved': False}
if args.after:
    assert load(dest / 'execution.json')['plan_sha256'] == report['plan_sha256']
    report['execution_sha256'] = digest(dest / 'execution.json')
with out.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({k: v for k, v in report.items() if k != 'checked_model_paths'}))

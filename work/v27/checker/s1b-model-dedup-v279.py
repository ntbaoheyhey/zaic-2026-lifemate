"""Independently rehash canonical and retained S1b model files before/after dedup."""
import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
dest = repo / 'work/v27/s1b-model-dedup-v279'
load = lambda path: json.loads(path.read_text())
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--after', action='store_true')
args = parser.parse_args()
out = dest / ('postcheck.json' if args.after else 'precheck.json')
assert not out.exists(), 'Preserve checker results'
plan = load(dest / 'plan.json')
assert len(plan['entries']) == 4
hashes = {}
model_files = []
for manifest_rel, pin in plan['manifests'].items():
    manifest = repo / manifest_rel
    assert digest(manifest) == pin
    release = load(manifest)
    for role, model in release['models'].items():
        for name, expected in model['files_sha256'].items():
            path = manifest.parent / 'package/models' / role / name
            assert path.is_file() and not path.is_symlink()
            stat = path.stat()
            inode = (stat.st_dev, stat.st_ino)
            if inode not in hashes:
                hashes[inode] = digest(path)
            assert hashes[inode] == expected, str(path)
            model_files.append({'path': str(path.relative_to(repo)), 'sha256': expected, 'bytes': stat.st_size})
assert len(model_files) == 32
for item in plan['entries']:
    src, dst = repo / item['source'], repo / item['target']
    a, b = src.stat(), dst.stat()
    assert hashes[(a.st_dev, a.st_ino)] == item['sha256'] == hashes[(b.st_dev, b.st_ino)]
    assert all(getattr(a, key) == getattr(b, key) for key in ('st_dev', 'st_size', 'st_mode', 'st_uid', 'st_gid', 'st_mtime_ns'))
    if args.after:
        assert a.st_ino == b.st_ino == item['source_stat']['st_ino']
    else:
        for path, expected in ((src, item['source_stat']), (dst, item['target_stat'])):
            assert all(getattr(path.stat(), key) == value for key, value in expected.items())
for rel, expected in plan['protected_archives'].items():
    assert all(getattr((repo / rel).stat(), key) == value for key, value in expected.items())
images = json.loads(subprocess.check_output(['docker', 'image', 'inspect', *plan['protected_images']], text=True, timeout=60))
actual = {tag: row['Id'] for row in images for tag in row.get('RepoTags', [])}
assert all(actual[tag] == pin for tag, pin in plan['protected_images'].items())
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'BYTE_IDENTICAL_STORAGE_POSTCHECK' if args.after else 'EXACT_STORAGE_DEDUP_PRECHECK',
          'separate_checker': True, 'model_files_rehashed': model_files, 'unique_inodes_rehashed': len(hashes),
          'plan_sha256': digest(dest / 'plan.json'), 'protected_images_verified': len(plan['protected_images']),
          'protected_archives_unchanged': len(plan['protected_archives']), 'model_loaded': False,
          'image_approved': False, 'free_gib': shutil.disk_usage(repo).free / 2**30}
if args.after:
    execution = load(dest / 'execution.json')
    assert execution['plan_sha256'] == report['plan_sha256']
    assert len(execution['steps']) == 4 and not execution['removed_artifact_paths']
    report['execution_sha256'] = digest(dest / 'execution.json')
with out.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({k: v for k, v in report.items() if k != 'model_files_rehashed'}))

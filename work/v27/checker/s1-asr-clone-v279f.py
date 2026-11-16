"""Independently rehash all bound models and exact metadata around APFS sharing."""
import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
out = repo / 'work/v27/s1-asr-clone-v279-fresh-0410'
load = lambda p: json.loads(p.read_text())
def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
def identity(path):
    s = path.stat()
    return {'device': s.st_dev, 'inode': s.st_ino, 'size': s.st_size, 'nlink': s.st_nlink}
def check_metadata(path, expected):
    assert path.is_file() and not path.is_symlink()
    assert all(getattr(path.stat(), key) == value for key, value in expected['stat'].items())
    names = subprocess.check_output(['xattr', str(path)], text=True).splitlines()
    actual = {}
    for name in names:
        raw = subprocess.check_output(['xattr', '-px', name, str(path)], text=True)
        actual[name] = hashlib.sha256(bytes.fromhex(raw)).hexdigest()
    assert actual == expected['xattrs_sha256']
    assert subprocess.check_output(['ls', '-lde', str(path)], text=True).splitlines()[1:] == expected['acl']
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--after', action='store_true')
args = parser.parse_args()
target = out / ('postcheck.json' if args.after else 'precheck.json')
assert not target.exists()
plan = load(out / 'plan.json')
assert len(plan['targets']) == 4 and len(plan['manifests']) == 5
for rel, pin in plan['scripts'].items():
    assert sha(repo / rel) == pin
probe_path = repo / 'outputs/handoff/v22/C/v27C-storage-clone-probe-v279.json'
assert sha(probe_path) == plan['probe_sha256'] and load(probe_path)['verdict'] == 'GO'
hashes, paths = {}, []
for rel, pin in plan['manifests'].items():
    manifest = repo / rel
    assert sha(manifest) == pin
    for role, model in load(manifest)['models'].items():
        for name, expected in model['files_sha256'].items():
            path = manifest.parent / 'package/models' / role / name
            assert path.is_file() and not path.is_symlink()
            key = (path.stat().st_dev, path.stat().st_ino)
            if key not in hashes:
                hashes[key] = sha(path)
            assert hashes[key] == expected
            paths.append({'path': str(path.relative_to(repo)), 'sha256': expected})
assert len(paths) == 80
source = repo / plan['source']
assert identity(source) == plan['source_before']['identity']
check_metadata(source, plan['source_before']['metadata'])
candidate = repo / plan['candidate']
for row in plan['targets']:
    path = repo / row['target']
    check_metadata(path, row['metadata'])
    if args.after:
        assert path.stat().st_ino == plan['candidate_identity']['inode']
        assert path.stat().st_nlink == 4
        assert path.stat().st_ino != source.stat().st_ino
    else:
        assert identity(path) == row['identity']
if args.after:
    assert not candidate.exists()
    assert load(out / 'execution.json')['plan_sha256'] == sha(out / 'plan.json')
else:
    assert identity(candidate) == plan['candidate_identity']
    check_metadata(candidate, plan['metadata'])
    assert sha(candidate) == plan['sha256']
for rel, expected in plan['protected']['archives'].items():
    path = repo / rel
    assert identity(path) == expected['identity']
    check_metadata(path, expected['metadata'])
pins = plan['protected']['images']
images = json.loads(subprocess.check_output(['docker', 'image', 'inspect', *pins], text=True, timeout=60))
actual = {tag: row['Id'] for row in images for tag in row.get('RepoTags', [])}
assert all(actual[tag] == pin for tag, pin in pins.items())
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'METADATA_PRESERVING_STORAGE_POSTCHECK' if args.after else 'EXACT_CLONE_REPLACEMENT_PRECHECK',
          'separate_checker': True, 'model_paths_rehashed': paths, 'unique_inodes_rehashed': len(hashes),
          'plan_sha256': sha(out / 'plan.json'), 'original_metadata_preserved': True,
          'S3_canonical_unchanged': True, 'images_unchanged': len(pins), 'archives_unchanged': len(plan['protected']['archives']),
          'free_gib': shutil.disk_usage(repo).free / 2**30, 'image_approved': False, 'source_inference_changed': False}
if args.after:
    report['execution_sha256'] = sha(out / 'execution.json')
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({key: value for key, value in report.items() if key != 'model_paths_rehashed'}))

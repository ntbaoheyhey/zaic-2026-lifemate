"""Stage or apply same-data APFS sharing while preserving all S1/S1b ASR metadata."""
import argparse
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from storage_clone_v279 import copy_metadata_only, digest, identity, metadata, native_clone

repo = Path(__file__).resolve().parents[2]
work = repo / 'work/v27'
out = work / 's1-asr-clone-v279-fresh-0410'
bus = repo / 'outputs/handoff/v22'
pin = '742ac441db0460e21715b5590a45bfc03087c6587fed1a8012373d49f8532db6'
contexts = [repo / 'outputs/release' / rel for rel in (
    'v24-solution1/context', 'v24-solution1-c21-013/context',
    'v24-solution1-c21-013-staging-01/context', 'v27-s1b/context')]
canonical = repo / 'outputs/release/v27-s3/context-v278'
suffix = Path('package/models/asr/model.safetensors')
source = canonical / suffix
candidate = out / 'candidate.safetensors'
lock = repo / 'outputs/handoff/disk-cleanup.lockdir'
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
load = lambda path: json.loads(path.read_text())
def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')
def docker(args):
    return subprocess.check_output(['docker'] + args, text=True, timeout=60)
def assert_idle():
    assert not (repo / 'outputs/handoff/mac-model.lockdir').exists()
    assert not docker(['ps', '-q']).strip()
    built = load(repo / 'outputs/release/v26-s2-pre/final-build-v279/image.json')
    checked = load(bus / 'C/v27C-S2-final-output-contract-v279.json')
    assert built['status'] == 'SEALED_IMAGE_BUILT_K1_PASS'
    assert checked['verdict'] == 'GO' and checked['image_id'] == built['image_id']
    assert not (repo / 'outputs/release/v27-s3/final-build-v278').exists()
    assert shutil.disk_usage(repo).free / 2**30 >= 95

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--execute', action='store_true')
args = parser.parse_args()
assert_idle()
assert not lock.exists()
if not args.execute:
    out.mkdir()
    probe_path = bus / 'C/v27C-storage-clone-probe-v279.json'
    probe = load(probe_path)
    assert probe['verdict'] == 'GO' and probe['separate_checker']
    assert digest(work / 'storage_clone_v279.py') == probe['implementation_sha256']
    original = contexts[0] / suffix
    expected = metadata(original)
    rows = []
    for context in contexts:
        path = context / suffix
        assert load(context / 'release.json')['models']['asr']['files_sha256']['model.safetensors'] == pin
        assert metadata(path) == expected and path.stat().st_nlink == 4
        rows.append({'target': str(path.relative_to(repo)), 'identity': identity(path), 'metadata': metadata(path)})
    assert len({row['identity']['inode'] for row in rows}) == 1
    assert source.stat().st_ino != original.stat().st_ino
    assert digest(original) == digest(source) == pin
    source_before = {'identity': identity(source), 'metadata': metadata(source)}
    images = [json.loads(row) for row in docker(['image', 'ls', '--no-trunc', '--format', 'json']).splitlines()]
    protected = {'images': {row['Repository'] + ':' + row['Tag']: row['ID'] for row in images if row['Repository'] != '<none>'},
                 'archives': {str(path.relative_to(repo)): {'identity': identity(path), 'metadata': metadata(path)} for path in (repo / 'outputs/release').rglob('*.tar.gz')}}
    lock.mkdir()
    try:
        save(lock / 'owner.json', {'time': now(), 'lane': 'A', 'pid': os.getpid(), 'operation': str(out.relative_to(repo))})
        assert_idle()
        native_clone(source, candidate)
        copy_metadata_only(original, candidate)
        assert digest(candidate) == pin and metadata(candidate) == expected
        assert source_before == {'identity': identity(source), 'metadata': metadata(source)}
        assert all(identity(repo / row['target']) == row['identity'] and metadata(repo / row['target']) == row['metadata'] for row in rows)
    finally:
        (lock / 'owner.json').unlink(missing_ok=True)
        lock.rmdir()
    plan = {'time': now(), 'status': 'CLONE_STAGED_REVIEW_PENDING', 'source': str(source.relative_to(repo)),
            'source_before': source_before, 'targets': rows, 'candidate': str(candidate.relative_to(repo)),
            'candidate_identity': identity(candidate), 'sha256': pin, 'metadata': expected,
            'manifests': {str((ctx / 'release.json').relative_to(repo)): digest(ctx / 'release.json') for ctx in contexts + [canonical]},
            'protected': protected, 'probe_sha256': digest(probe_path),
            'scripts': {str(path.relative_to(repo)): digest(path) for path in (Path(__file__), work / 'storage_clone_v279.py', work / 'checker/s1-asr-clone-v279f.py')},
            'original_model_mutated': False, 'image_approved': False}
    save(out / 'plan.json', plan)
    print(json.dumps({'status': plan['status'], 'targets': 4, 'candidate_bytes': candidate.stat().st_size, 'model_mutated': False}))
    raise SystemExit

plan = load(out / 'plan.json')
review = load(out / 'precheck.json')
assert review['verdict'] == 'GO' and review['separate_checker']
assert review['plan_sha256'] == digest(out / 'plan.json')
assert 0 <= (datetime.fromisoformat(now()) - datetime.fromisoformat(review['time'])).total_seconds() < 600
assert not (out / 'started.json').exists(), 'Preserve a prior application'
assert identity(candidate) == plan['candidate_identity'] and metadata(candidate) == plan['metadata']
assert digest(candidate) == pin
assert {'identity': identity(source), 'metadata': metadata(source)} == plan['source_before']
for relative, expected in plan['scripts'].items():
    assert digest(repo / relative) == expected
for row in plan['targets']:
    assert identity(repo / row['target']) == row['identity'] and metadata(repo / row['target']) == row['metadata']
paths = [source, candidate] + [repo / row['target'] for row in plan['targets']]
handles = subprocess.run(['lsof', '-F', 'pfn', '--', *map(str, paths)], capture_output=True, text=True, timeout=30)
save(out / 'open-handles.json', {'time': now(), 'returncode': handles.returncode, 'stdout': handles.stdout, 'stderr': handles.stderr})
assert handles.returncode == 1 and not handles.stdout and not handles.stderr
lock.mkdir()
try:
    save(lock / 'owner.json', {'time': now(), 'lane': 'A', 'pid': os.getpid(), 'operation': str(out.relative_to(repo))})
    assert_idle()
    before = shutil.disk_usage(repo).free
    save(out / 'started.json', {'time': now(), 'plan_sha256': digest(out / 'plan.json'), 'free_bytes': before})
    for index, row in enumerate(plan['targets']):
        target = repo / row['target']
        old = identity(target)
        assert all(old[key] == row['identity'][key] for key in ('device', 'inode', 'size'))
        assert metadata(target) == row['metadata']
        tmp = target.with_name(target.name + '.v279-clone-tmp')
        assert not tmp.exists()
        os.link(candidate, tmp)
        os.replace(tmp, target)
        assert target.stat().st_ino == candidate.stat().st_ino and metadata(target) == row['metadata']
        save(out / ('step-' + str(index) + '.json'), {'time': now(), 'target': row['target'], 'identity': identity(target)})
    candidate.unlink()
finally:
    (lock / 'owner.json').unlink(missing_ok=True)
    lock.rmdir()
after = shutil.disk_usage(repo).free
report = {'time': now(), 'status': 'METADATA_PRESERVING_CLONE_APPLIED_POSTCHECK_PENDING',
          'plan_sha256': digest(out / 'plan.json'), 'precheck_sha256': digest(out / 'precheck.json'),
          'free_before_bytes': before, 'free_after_bytes': after, 'observed_free_delta_bytes': after - before,
          'removed_artifact_paths': [], 'source_data_or_metadata_mutated': False,
          'in_place_model_writes': False, 'Docker_mutated': False,
          'restore': 'All four S1/S1b paths retain identical bytes and metadata on an independent APFS clone inode. Protected archives are untouched; no original content or metadata needs recovery.'}
save(out / 'execution.json', report)
print(json.dumps({'status': report['status'], 'observed_free_delta_gib': (after - before) / 2**30, 'free_gib': after / 2**30}))

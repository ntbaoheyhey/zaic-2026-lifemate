"""Recheck the actual storage outcome; never infer reclaimed capacity from size."""
import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
work = repo / 'work/v27'
load = lambda p: json.loads(p.read_text())
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
done = work / 's1b-model-dedup-v279'
post = load(done / 'postcheck.json')
assert post['verdict'] == 'GO' and post['separate_checker']
assert post['plan_sha256'] == digest(done / 'plan.json')
assert post['execution_sha256'] == digest(done / 'execution.json')
assert len(post['model_files_rehashed']) == 32
plan = load(done / 'plan.json')
for item in plan['entries']:
    source, target = repo / item['source'], repo / item['target']
    assert source.stat().st_ino == target.stat().st_ino
    assert digest(target) == item['sha256']
for rel, pin in plan['manifests'].items():
    assert digest(repo / rel) == pin
for rel, expected in plan['protected_archives'].items():
    assert all(getattr((repo / rel).stat(), key) == value for key, value in expected.items())
inventory = load(work / 'model-copy-inventory-20261116T003041/receipt.json')
asr = next(row for row in inventory['groups'] if row['declared_sha256'] == '742ac441db0460e21715b5590a45bfc03087c6587fed1a8012373d49f8532db6')
targets = [row for row in asr['paths'] if row['path'].startswith('outputs/release/v26-s2-pre/')]
assert len(targets) == 4
for row in targets:
    path = repo / row['path']
    stat = path.stat()
    assert (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_nlink) == (row['device'], row['inode'], row['bytes'], row['mtime_ns'], row['nlink'])
assert digest(repo / targets[0]['path']) == asr['declared_sha256']
xattrs = subprocess.check_output(['xattr', str(repo / targets[0]['path'])], text=True).splitlines()
assert 'com.apple.provenance' in xattrs
for name in ('s2-asr-dedup-v279', 's2-asr-dedup-v279-attempt02'):
    folder = work / name
    assert not (folder / 'plan.json').exists() and not (folder / 'started.json').exists()
    assert not (folder / 'execution.json').exists()
assert 'AttributeError' in (work / 's2-asr-dedup-v279/attempt01.log').read_text()
assert 'AssertionError' in (work / 'dedup-s2-asr-v279-attempt02.log').read_text()
assert not (repo / 'outputs/handoff/disk-cleanup.lockdir').exists()
execution = load(done / 'execution.json')
assert abs(execution['observed_free_delta_bytes']) < 2**20
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'verdict': 'GO', 'scope': 'STORAGE_OUTCOME_ONLY_NO_CAPACITY_OR_IMAGE_APPROVAL',
          'separate_checker': True, 's1b_postcheck_sha256': digest(done / 'postcheck.json'),
          's1b_paths_byte_identical': 4, 's1b_physical_capacity_reclaimed_gib': 0,
          's2_plan_verdict': 'NO-GO', 's2_targets_verified_unchanged': len(targets),
          's2_reason': 'Native extended attributes differ; both preparations failed before plan/model mutation. No third retry.',
          's2_asr_sha256': asr['declared_sha256'], 's2_xattr_names': xattrs,
          'failed_attempt_log_sha256': {str(path.relative_to(repo)): digest(path) for path in (work / 's2-asr-dedup-v279/attempt01.log', work / 'dedup-s2-asr-v279-attempt02.log')},
          'free_gib': shutil.disk_usage(repo).free / 2**30, 'image_approved': False,
          'source_inference_changed': False, 'model_loaded': False}
out = repo / 'outputs/handoff/v22/C/v27C-storage-outcomes-v279.json'
with out.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))

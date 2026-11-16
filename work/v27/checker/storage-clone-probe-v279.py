"""Independently verify native clone probe bytes and original model metadata."""
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
out = repo / 'work/v27/storage-clone-probe-v279'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
record = load(out / 'receipt.json')
original = repo / record['original']
fixture, clone = out / 'fixture.bin', out / 'clone.bin'
expected = bytes(range(256)) * 256
assert fixture.read_bytes() == clone.read_bytes() == expected
assert fixture.stat().st_ino != clone.stat().st_ino
before = record['original_before']
stat = original.stat()
assert {'device': stat.st_dev, 'inode': stat.st_ino, 'size': stat.st_size, 'nlink': stat.st_nlink} == before['identity']
for path in (original, clone):
    assert not path.is_symlink()
    assert all(getattr(path.stat(), key) == value for key, value in before['metadata']['stat'].items())
    names = subprocess.check_output(['xattr', str(path)], text=True).splitlines()
    actual = {}
    for name in names:
        raw = subprocess.check_output(['xattr', '-px', name, str(path)], text=True)
        actual[name] = hashlib.sha256(bytes.fromhex(raw)).hexdigest()
    assert actual == before['metadata']['xattrs_sha256']
    assert subprocess.check_output(['ls', '-lde', str(path)], text=True).splitlines()[1:] == before['metadata']['acl']
assert 'com.apple.provenance' in before['metadata']['xattrs_sha256']
assert sha(repo / 'work/v27/storage_clone_v279.py') == record['implementation_sha256']
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': '64KIB_NATIVE_CLONE_METADATA_PROBE_ONLY', 'separate_checker': True,
          'actual_bytes': len(expected), 'fixture_sha256': hashlib.sha256(expected).hexdigest(),
          'producer_receipt_sha256': sha(out / 'receipt.json'),
          'implementation_sha256': record['implementation_sha256'],
          'original_metadata_unchanged': True, 'model_mutated': False, 'real_replacement_approved': False}
target = repo / 'outputs/handoff/v22/C/v27C-storage-clone-probe-v279.json'
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))

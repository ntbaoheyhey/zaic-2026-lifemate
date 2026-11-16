"""Check exact obsolete archives for a user-reviewed storage exception; never delete."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
bus = root / 'outputs/handoff/v22'
first = load(bus / 'C/v26B-s1-tar-final-review.json')['archive']
second = load(root / 'outputs/release/v27-s1b/archive-receipt.json')
portal = load(bus / 'B2A.json')
assert portal['s1_portal_test']['result'].startswith('FAIL')
assert portal['s1b_portal_test']['result'].startswith('FAIL')
records = []
for original in (first, second):
    p = root / original['archive']
    assert p.is_file() and not p.is_symlink()
    stat = p.stat()
    assert stat.st_size == original['bytes']
    md5, sha256 = hashlib.md5(), hashlib.sha256()
    with p.open('rb') as f:\n+        while block := f.read(8 * 2**20):
            md5.update(block)
            sha256.update(block)
    assert md5.hexdigest() == original['md5'] and sha256.hexdigest() == original['sha256']
    after = p.stat()
    assert (stat.st_ino, stat.st_size, stat.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
    records.append({k: original[k] for k in ('archive', 'bytes', 'md5', 'sha256', 'image_id')})
    print(json.dumps({'archive': original['archive'], 'exact_hashes': 'PASS'}), flush=True)
target = root / 'work/v27/c720-storage-exception-review-v279.json'
assert not target.exists()
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO', 'separate_checker': True,
          'scope': 'Exact two-file proposal identity only; requires explicit user override before any deletion.',
          'proposal_sha256': sha(root / 'work/v27/c720-storage-exception-proposal-v279.md'), 'archives': records,
          'total_bytes': sum(r['bytes'] for r in records), 'logical_gib': sum(r['bytes'] for r in records) / 2**30,
          'current_free_gib': shutil.disk_usage(root).free / 2**30, 'user_approved': False, 'files_deleted': [],
          'protected_rule': 'codex-v27-single.md section1: Never delete sealed archives, DONE files, collected outputs of scored files, or S1.'}
target.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'verdict': 'GO', 'logical_gib': report['logical_gib'], 'user_approved': False}))

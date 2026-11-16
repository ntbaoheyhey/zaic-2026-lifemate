import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path.cwd().parents[1]
BUS = ROOT / 'outputs/handoff/v22'
S1 = ROOT / 'outputs/release/v24-solution1-c21-013'
verdict = json.loads((BUS / 'C2B.json').read_text())['tar_verdict']
ready = json.loads((S1 / 's1-ready-receipt.json').read_text())
assert verdict['status'] == 'GO' and verdict['tar_go']
assert verdict['stage'] == 'S1' and not verdict['blockers']
keys = ['archive', 'bytes', 'md5', 'sha256', 'image_id', 'image_tag',
        'source_commit', 'release_sha256']
for key in keys:
    assert verdict[key] == ready[key], key
report = ROOT / verdict['report']
assert hashlib.sha256(report.read_bytes()).hexdigest() == verdict['report_sha256']
for name, expected in [('release.json', verdict['release_sha256']),
                       ('parity.json', ready['parity_sha256']),
                       ('SUBMIT.md', ready['submit_sha256'])]:
    assert hashlib.sha256((S1 / name).read_bytes()).hexdigest() == expected, name
archive = ROOT / verdict['archive']
before = archive.stat()
assert before.st_size == verdict['bytes']
md5, sha = hashlib.md5(), hashlib.sha256()
with archive.open('rb') as handle:
    while block := handle.read(8 * 1024 * 1024):
        md5.update(block)
        sha.update(block)
after = archive.stat()
assert (before.st_ino, before.st_size, before.st_mtime_ns) == (
    after.st_ino, after.st_size, after.st_mtime_ns)
assert md5.hexdigest() == verdict['md5']
assert sha.hexdigest() == verdict['sha256']
receipt = {
    'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'status': 'EXACT_C_GO_AND_ARCHIVE_BINDINGS_VERIFIED',
    **{key: verdict[key] for key in keys},
    'C_verdict_time': verdict['time'],
    'C_report': verdict['report'],
    'C_report_sha256': verdict['report_sha256'],
    'archive_bytes_rehashed': True,
    'source_manifest_unchanged': True,
}
destination = S1 / 's1-go-intake.json'
with destination.open('x') as handle:
    handle.write(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt, indent=2))

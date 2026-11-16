"""Read-only review of v27.9 S3 prerequisites; never creates a seal or image."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
out = root/'outputs/release/v27-s3'
bus = root/'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
required = [
    out/'parity-evidence-v278/summary.json',
    bus/'C/v27C-S3-full-parity-v278.json',
    bus/'C/v27C-S3-seal-v278.json',
    out/'final-build-v278/image.json',
    bus/'C/v27C-S3-final-output-contract-v278.json',
]
prepared = load(root/'work/v27/finishing-v279-model-freeze.json')
for name, record in prepared['operations'].items():
    assert sha(root/'work/v27'/name) == record['sha256']
    assert sha(root/'work/v27'/record['source']) == record['source_sha256']
    if name.startswith(('seal-s3-', 'build-s3-final-')):
        text = (root/'work/v27'/name).read_text()
        assert '2026-11-16T22:00:00+07:00' in text and '2026-11-16T20:30' not in text
missing = [str(p.relative_to(root)) for p in required if not p.exists()]
candidate = bus/'LB2A.json'
print(json.dumps({'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'status':'PENDING_RAW_PARITY_OR_FINAL_GATES' if missing else 'REQUIRED_RECEIPTS_PRESENT_REVIEW_NEXT',
    'missing':missing,'operation_hashes_verified':len(prepared['operations']),
    'LB2A':load(candidate) if candidate.exists() else None,
    'disk_free_gib':shutil.disk_usage(root).free/2**30,
    'mutated':False,'seal_approved':False,'image_approved':False,'archive_approved':False}))

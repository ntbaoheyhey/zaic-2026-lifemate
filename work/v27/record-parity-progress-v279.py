"""Record checked S3 shard progress and quota-limited owned reserve capacity."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
snapshot_path = repo / load(repo / 'work/v27/live-v279-A/latest.json')['summary']
snapshot = load(snapshot_path)
claims = load(repo / 'outputs/handoff/kaggle-claims.json')['claims']
prepared = load(repo / 'outputs/release/v27-s3/qualification-preparation-v278/receipt.json')
jobs = []
for item in prepared['jobs']:
    claim = next(c for c in claims if c['job'] == item['job'])
    row = {'job': item['job'], 'account': item['account'], 'mode': item['mode'], 'shard': item['shard'],
           'claim_status': claim['status'], 'last_remote_status': claim.get('last_remote_status')}
    path = bus / 'C' / ('v27C-' + item['job'] + '.json')
    if path.exists():
        checked = load(path)
        collection = repo / 'outputs/kaggle' / item['job'] / 'collected/collection.json'
        assert checked['collection_sha256'] == sha(collection) and checked['separate_checker']
        assert not checked['full_parity_approved'] and not checked['image_approved']
        row.update(checker=str(path.relative_to(repo)), checker_sha256=sha(path), verdict=checked['verdict'])
        if checked['verdict'] == 'GO':
            row['samples'] = checked['samples']
            if item['mode'] == 'p50':
                row.update(p50_identical=checked['p50']['identical'], timeouts50=checked['timeouts_at_50s'],
                           t4_over27_5=checked['over_27_5s'])
    jobs.append(row)
report = {'time': stamp.isoformat(), 'status': 'PARTIAL_RAW_QUALIFICATION',
          'jobs': jobs, 'checked_GO_jobs': sum(r.get('verdict') == 'GO' for r in jobs),
          'required_jobs': 5, 'snapshot': str(snapshot_path.relative_to(repo)),
          'snapshot_sha256': sha(snapshot_path), 'full_parity_approved': False, 'image_approved': False}
dest = repo / 'outputs/release/v27-s3' / ('parity-progress-' + stamp.strftime('%Y%m%dT%H%M%S') + '.json')
with dest.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
path = bus / 'V27-NOW.md'
lines = path.read_text().splitlines()
lines[0] = stamp.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
lines = [line for line in lines if not line.startswith(('S3 checked raw progress:', 'Idle A accounts:', 'Disk free'))]
at = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
complete = next(r for r in jobs if r['job'] == 'v27b-s3-p50-p1-02')
assert complete['verdict'] == 'GO' and complete['p50_identical'] == 317
account = next(r for r in snapshot if r['account'] == 'acc7')
assert account['complete'] and account['quota_h'] < 4
lines[at:at] = [
    'S3 checked raw progress: P50p1 COMPLETE/collected/independent GO;317/317 exact,timeout50=1,T4>27.5s=11. Four other S3 jobs remain; no full-parity/seal/image approval. Evidence ' + str(dest.relative_to(repo)) + '.',
    f"Idle A accounts: acc7 quota{account['quota_h']:.3f}h at{account['time'][11:16]}; below the shortest remaining sealed parity plan3.0GPUh+1.0h reserve. Assign next checked short weights-export/swap task when available; no duplicate active job or cap shortening.",
    f'Disk free{shutil.disk_usage(repo).free/2**30:.2f}GiB; floors80/95 for build-export-load; protected artifacts retained.',
]
for i, line in enumerate(lines):
    if line.startswith('| acc7 |'):
        lines[i] = f"| acc7 | v27b-s3-p50-p1-02:COLLECTED_CHECKER_GO | {account['quota_h']:.3f} ({account['time'][11:16]}) | Short export/swap reserve; remaining parity plans exceed quota plus1h reserve |"
path.write_text('\n'.join(lines) + '\n')
print(json.dumps({'status': report['status'], 'checked_GO_jobs': report['checked_GO_jobs'],
                  'p50_shard1_identical': 317, 'full_parity_approved': False, 'image_approved': False}))

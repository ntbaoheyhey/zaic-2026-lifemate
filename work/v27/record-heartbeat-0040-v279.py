"""Record the fresh owned snapshot and independently checked storage facts."""
import hashlib
import json
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
latest = load(repo / 'work/v27/live-v279-A/latest.json')
snapshot_path = repo / latest['summary']
snapshot = load(snapshot_path)
owned = load(bus / 'LANES.json')['lanes']['A']['accounts']
assert {row['account'] for row in snapshot} == set(owned)
assert all(row['complete'] for row in snapshot)
assert 0 <= (now - datetime.fromisoformat(latest['time'])).total_seconds() < 600
counts = Counter(job['status'] for row in snapshot for job in row['jobs'])
assert not set(counts) - {'RUNNING', 'QUEUED'}, 'Collect terminal jobs before recording'
assert not (bus / 'LB2A.json').exists(), 'Review the new candidate first'
assert load(bus / 'A2B.json').get('final_llm') is None
storage_path = bus / 'C/v27C-storage-outcomes-v279.json'
storage = load(storage_path)
assert storage['verdict'] == 'GO' and storage['separate_checker'] and not storage['image_approved']
assert storage['s1b_physical_capacity_reclaimed_gib'] == 0
assert storage['s2_plan_verdict'] == 'NO-GO' and storage['s2_targets_verified_unchanged'] == 4
selected = {}
for kind, release in (('S3', 'v27-s3'), ('S2', 'v26-s2-pre')):
    registry = repo / 'outputs/release' / release / 'qualification-rescue-v279/receipt.json'
    jobs = load(registry)['jobs']
    assert len(jobs) == 5
    checks = []
    for job in jobs:
        review = bus / 'C' / ('v27C-' + job['job'] + '.json')
        if review.exists():
            raw = load(review)
            assert raw['verdict'] == 'GO' and not raw['full_parity_approved']
            checks.append({'job': job['job'], 'receipt': str(review.relative_to(repo)), 'sha256': sha(review)})
    selected[kind] = {'checked': len(checks), 'total': 5, 'raw_checks': checks, 'registry_sha256': sha(registry)}
assert selected['S3']['checked'] == selected['S2']['checked'] == 2
free = shutil.disk_usage(repo).free / 2**30
assert free >= 95
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
for index, line in enumerate(lines):
    if line.startswith('LANES ownership verified;'):
        lines[index] = 'LANES ownership verified; only A accounts below. LB2A absent at' + now.strftime('%H:%M') + '; retain scored S3 default until a checked replacement qualifies.'
    if line.startswith('Latest heartbeat evidence:'):
        lines[index] = f'Latest heartbeat evidence: {counts["RUNNING"]} RUNNING/{counts["QUEUED"]} QUEUED at00:38-00:39; no terminal job. S3/S2 remain2/5 selected raw jobs checked. Onlyacc7 idle, quota3.609h below full6h cap+1h reserve. Disk{free:.2f}GiB.'
    if line.startswith('Disk free'):
        lines[index] = f'Disk free{free:.2f}GiB; floors80/95 for build-export-load. No physical capacity reclaimed from APFS-cloned S1b weights; an approximately15GiB tar may leave less than95GiB for import.'
    if line.startswith('| acc6 |'):
        parts = line.split('|')
        parts[-2] = ' Collect/check selected S2 P50p1 at terminal; original S3 P30 is old-source diagnostic only '
        lines[index] = '|'.join(parts)
    if line.startswith('| acc7 |'):
        parts = line.split('|')
        parts[-2] = ' Short export reserve only; quota below full parity cap plus1h; do not reduce caps '
        lines[index] = '|'.join(parts)
    if line.startswith(('| acc2 |', '| acc3 |', '| acc10 |', '| acc15 |', '| acc19 |')):
        parts = line.split('|')
        parts[-2] = ' Original attempt now RUNNING; retain outputs as diagnostic only; never replace fixed selection by metrics '
        lines[index] = '|'.join(parts)
at = next(index for index, line in enumerate(lines) if line.startswith('| Account'))
lines[at:at] = [
    'Storage outcome00:39: C/v27C-storage-outcomes-v279 GO for facts only. S1b4 model paths now share identical canonical S1 inodes; independent32-path pre/post hashes,16 image IDs and2 archives unchanged. Existing APFS clones meant0GiB real capacity reclaimed; never count11.09GiB logical duplication as available.',
    'S2 ASR storage plan NO-GO: macOS os.listxattr unavailable, then native xattr found com.apple.provenance on S2 while S3 has none. Both attempts failed before plan/model mutation; all4 S2 ASR links and hashes verified unchanged. Preserve logs; no third hardlink retry. No model/source/image/archive approval added.',
]
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
report = {'time': now.isoformat(), 'status': 'OWNED_REFRESH_AND_CHECKED_STORAGE_OUTCOME',
          'snapshot': str(snapshot_path.relative_to(repo)), 'snapshot_sha256': sha(snapshot_path),
          'status_counts': dict(counts), 'selected_raw_progress': selected,
          'storage_checker': str(storage_path.relative_to(repo)), 'storage_checker_sha256': sha(storage_path),
          'disk_free_gib': free, 'physical_gib_reclaimed': 0, 'source_inference_changed': False,
          'model_loaded': False, 'Docker_mutated': False, 'public_files_modified': False,
          'final_llm_selected': False, 'image_approved': False, 'NOW_sha256': sha(bus / 'V27-NOW.md')}
path = repo / 'work/v27' / ('heartbeat-results-' + now.strftime('%Y%m%dT%H%M%S') + '.json')
with path.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
ledger = repo / 'outputs/cleanup/ledger.jsonl'
with ledger.open('a') as stream:
    stream.write(json.dumps({'time': now.isoformat(), 'session': 'V27', 'freed_gib': 0,
                            'df_after_gib': free, 'items': ['Four byte-identical S1b model links; APFS clone storage already shared'],
                            'removed_artifact_paths': [], 'receipt': str(storage_path.relative_to(repo))}) + '\n')
print(json.dumps({'receipt': str(path.relative_to(repo)), 'counts': dict(counts), 'disk_free_gib': free,
                  'selected_GO': {kind: value['checked'] for kind, value in selected.items()}, 'image_approved': False}))

"""Publish checked S2 archive preparation and fresh owned state only."""
import hashlib
import json
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
paths = {key: bus / 'C' / name for key, name in {
    'reference': 'v27C-S2-scored-reference-v279.json',
    'archive_operations': 'v27C-S2-archive-operations-prepared-v279.json',
    'selection_operations': 'v27C-S2-operations-v279.json',
}.items()}
reviews = {key: load(path) for key, path in paths.items()}
assert all(value['verdict'] == 'GO' and value['separate_checker'] for value in reviews.values())
assert len(reviews['archive_operations']['scripts']) == 10
for name, pin in reviews['archive_operations']['scripts'].items():
    assert sha(repo / 'work/v27' / name) == pin
assert len(reviews['archive_operations']['missing_evidence_guards']) == 5
assert len(reviews['reference']['negative_checks']) == 6
assert reviews['reference']['rows'][0]['user_reported_score'] == 55.62
latest = load(repo / 'work/v27/live-v279-A/latest.json')
snapshot_path = repo / latest['summary']
snapshot = load(snapshot_path)
assert all(row['complete'] for row in snapshot)
assert 0 <= (now - datetime.fromisoformat(latest['time'])).total_seconds() < 600
counts = Counter(job['status'] for row in snapshot for job in row['jobs'])
assert not set(counts) - {'RUNNING', 'QUEUED'}, 'Collect terminal output before bookkeeping'
assert not (bus / 'v27-VK2.done').exists() and load(bus / 'A2B.json').get('final_llm') is None
candidate = (bus / 'LB2A.json').exists()
assert not candidate, 'Inspect candidate before recording unchanged shipping leader'
free = shutil.disk_usage(repo).free / 2**30
assert free >= 80
disk_path = repo / 'work/v27/docker-disk-review-20261116T000406/receipt.json'
disk = load(disk_path)
assert disk['status'] == 'READ_ONLY_INVENTORY_NO_CLEANUP' and disk['bytes_reclaimed'] == 0
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
replacements = {
    'LANES ownership verified;': 'LANES ownership verified; only A accounts below. LB2A absent at' + now.strftime('%H:%M') + '; retain scored S3 default until a checked replacement qualifies.',
    'S2 remaining preparation:': 'S2 archive operations PREPARED: ten CPU3/VM/export/tar/import/static/content/final-C4 copies compiled; independent C/v27C-S2-archive-operations-prepared-v279 GO on8 wrong-config cases/5 missing-evidence guards. All successful production paths remain unexecuted; no S2 seal/image/archive approval.',
    'Latest heartbeat evidence:': f'Latest heartbeat evidence: {counts["RUNNING"]} RUNNING/{counts["QUEUED"]} QUEUED; no terminal selected job. S3/S2 remain2/5 raw jobs checked. Sole idleacc7 lacks full-job quota+reserve. Disk{free:.2f}GiB.',
}
for index, line in enumerate(lines):
    for prefix, replacement in replacements.items():
        if line.startswith(prefix):
            lines[index] = replacement
    if line.startswith('| acc6 |'):
        parts = line.split('|')
        parts[-2] = ' Collect/check selected S2 P50p1 at terminal; original S3 P30 is old-source diagnostic only '
        lines[index] = '|'.join(parts)
    if line.startswith('| acc7 |'):
        parts = line.split('|')
        parts[-2] = ' Short export reserve only; quota below remaining full-parity cap plus1h; do not reduce caps '
        lines[index] = '|'.join(parts)
    if line.startswith(('| acc2 |', '| acc3 |', '| acc10 |', '| acc15 |', '| acc19 |')):
        parts = line.split('|')
        parts[-2] = ' Preserve original attempt; terminal outputs diagnostic only, never replace fixed selected rescue '
        lines[index] = '|'.join(parts)
notes = [
    'S2 scored reference: C/v27C-S2-scored-reference-v279 GO rehashes17 retained files and rejects6 contract mismatches; CN4=55.62 with recovery-only cap3. No new public measurement/output/hand-off. Final C4 binds this exact F4 reference and checked context dossier.',
    'S2 complete commands: README-v279-A-next.md now covers seal/build/K5/CPU3/export/tar/import/static/content/final C4. Preparation passes never substitute for the missing real image/archive receipts.',
    'Disk inventory: work/v27/docker-disk-review-20261116T000406/receipt.json;16images/3stopped containers/51cache records; no deletion. Reported reclaimable bytes include protected/shared layers and are not available-capacity proof. Recheck95GiB before build/export/import,80GiB throughout.',
]
at = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
lines[at:at] = notes
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
report = {'time': now.isoformat(), 'status': 'CHECKED_S2_OPERATIONS_NO_IMAGE_APPROVAL',
    'receipts': {key: {'path': str(path.relative_to(repo)), 'sha256': sha(path)} for key, path in paths.items()},
    'snapshot': str(snapshot_path.relative_to(repo)), 'snapshot_sha256': sha(snapshot_path),
    'status_counts': dict(counts), 'disk_review_sha256': sha(disk_path), 'disk_free_gib': free,
    'source_changed': False, 'model_loaded': False, 'Docker_mutation': False,
    'public_files_modified': False, 'final_llm_selected': False, 'image_approved': False,
    'NOW_sha256': sha(bus / 'V27-NOW.md'), 'readme_sha256': sha(repo / 'work/v27/README-v279-A-next.md')}
path = repo / 'work/v27' / ('heartbeat-results-' + now.strftime('%Y%m%dT%H%M%S') + '.json')
with path.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'status': report['status'], 'receipt': str(path.relative_to(repo)),
    'status_counts': dict(counts), 'disk_free_gib': free}))

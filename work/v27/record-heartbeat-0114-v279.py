"""Record collected S2 notebook evidence without changing qualification selection."""
import hashlib
import json
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
latest = load(repo / 'work/v27/live-v279-A/latest.json')
snapshot_path = repo / latest['summary']
snapshot = load(snapshot_path)
assert 0 <= (now - datetime.fromisoformat(latest['time'])).total_seconds() < 600
assert all(row['complete'] for row in snapshot)
assert {row['account'] for row in snapshot} == set(load(bus / 'LANES.json')['lanes']['A']['accounts'])
assert not (bus / 'LB2A.json').exists(), 'Review the new candidate before bookkeeping'
assert load(bus / 'A2B.json').get('final_llm') is None
claims = load(repo / 'outputs/handoff/kaggle-claims.json')['claims']
counts = Counter(job['status'] for row in snapshot for job in row['jobs'])
terminal = []
for row in snapshot:
    for job in row['jobs']:
        if job['status'] not in {'RUNNING', 'QUEUED'}:
            claim = next(item for item in claims if item['job'] == job['job'])
            assert claim['account'] == row['account'] and claim['status'] == 'done'
            collection = repo / 'outputs/kaggle' / job['job'] / 'collected/collection.json'
            assert load(collection)['remote_status'] == job['status']
            terminal.append(job['job'])
assert terminal == ['v27b-s2pre-notebook-p0-02']
progress = {}
for kind, release in (('S3', 'v27-s3'), ('S2', 'v26-s2-pre')):
    registry = repo / 'outputs/release' / release / 'qualification-rescue-v279/receipt.json'
    jobs = load(registry)['jobs']
    assert len(jobs) == 5
    checks = []
    for job in jobs:
        review = bus / 'C' / ('v27C-' + job['job'] + '.json')
        if review.exists():
            raw = load(review)
            collection_path = repo / 'outputs/kaggle' / job['job'] / 'collected/collection.json'
            collection = load(collection_path)
            assert raw['verdict'] == 'GO' and raw['separate_checker']
            assert not raw['full_parity_approved'] and not raw['image_approved']
            assert raw['collection_sha256'] == sha(collection_path)
            for name, pin in collection['files_sha256'].items():
                assert sha(collection_path.parent / name) == pin
            checks.append({'job': job['job'], 'receipt': str(review.relative_to(repo)),
                           'receipt_sha256': sha(review), 'samples': raw['samples']})
    progress[kind] = {'checked': len(checks), 'total': 5, 'receipts': checks,
                      'registry_sha256': sha(registry)}
assert progress['S3']['checked'] == 2 and progress['S2']['checked'] == 3
free = shutil.disk_usage(repo).free / 2**30
assert free >= 95
notebook_path = bus / 'C/v27C-v27b-s2pre-notebook-p0-02.json'
notebook = load(notebook_path)
assert notebook['notebook_execution']['cells_executed'] == 4
assert notebook['notebook_execution']['all_cells_unchanged']
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
for index, line in enumerate(lines):
    if line.startswith('LANES ownership verified;'):
        lines[index] = 'LANES ownership verified; only A accounts below. LB2A absent at' + now.strftime('%H:%M') + '; retain scored S3 default until a checked replacement qualifies.'
    elif line.startswith('S2-pre selected:'):
        lines[index] = 'S2-pre selected: P30p0/P30p1 and notebook02/acc14 collected/checker GO (3/5). Fixed P50p0-02/acc11 QUEUED, P50p1-02/acc6 RUNNING at01:13; originals remain diagnostic. Registry qualification-rescue-v279/receipt.json unchanged; no full parity/seal.'
    elif line.startswith('Latest heartbeat evidence:'):
        lines[index] = f'Latest heartbeat evidence: {counts["RUNNING"]} RUNNING/{counts["QUEUED"]} QUEUED plus S2 notebook COMPLETE at01:13, now collected/independent GO. S3=2/5 and S2=3/5 selected raw checks. Acc7/acc14 idle; no uncollected terminal job in this snapshot. Disk{free:.2f}GiB.'
    elif line.startswith('Idle A accounts:'):
        lines[index] = 'Idle A accounts: acc7 quota3.609h below6h cap+1h reserve; acc14 quota13.175h after checked notebook completion. Reserve for checked swap or diagnosed repair; remaining fixed selections are active, no duplicate launch.'
    elif line.startswith('Disk free'):
        lines[index] = f'Disk free{free:.2f}GiB; floors80/95 for build-export-load; preserve S1/S1b/S3/sealed archives and measured storage receipts. Recheck real free space before each operation.'
    elif line.startswith('| acc14 |'):
        lines[index] = '| acc14 | v27b-s2pre-notebook-p0-02:COLLECTED_CHECKER_GO; 0 active | 13.175 (01:13) | Checked swap/diagnosed repair reserve; no duplicate active selection |'
    elif line.startswith(('| acc2 |', '| acc3 |', '| acc10 |', '| acc15 |', '| acc19 |')):
        parts = line.split('|'); parts[-2] = ' Retain original terminal output as diagnostic only; preserve fixed selected rescues '; lines[index] = '|'.join(parts)
    elif line.startswith('| acc6 |'):
        parts = line.split('|'); parts[-2] = ' Collect/check selected S2 P50p1; original S3 P30 is old-source diagnostic only '; lines[index] = '|'.join(parts)
    elif line.startswith('| acc7 |'):
        parts = line.split('|'); parts[-2] = ' Short export reserve; quota below full parity cap plus1h, do not shorten caps '; lines[index] = '|'.join(parts)
at = next(index for index, line in enumerate(lines) if line.startswith('| Account'))
lines[at:at] = ['S2 notebook raw checker01:14: C/v27C-v27b-s2pre-notebook-p0-02.json GO;317 rows,4 unchanged executed cells, exact release37a53790/sourcef616445c. Wall6018.610s/10800s exit0; full notebook/CLI equality awaits selected P50. No image approval.']
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
report = {'time': now.isoformat(), 'status': 'TERMINAL_S2_NOTEBOOK_COLLECTED_AND_CHECKED',
          'snapshot': str(snapshot_path.relative_to(repo)), 'snapshot_sha256': sha(snapshot_path),
          'snapshot_status_counts': dict(counts), 'terminal_collected': terminal,
          'selected_raw_progress': progress, 'disk_free_gib': free,
          'notebook_checker_sha256': sha(notebook_path), 'full_parity_approved': False,
          'image_approved': False, 'final_llm_selected': False, 'new_gpu_launch': False,
          'NOW_sha256': sha(bus / 'V27-NOW.md')}
dest = repo / 'work/v27' / ('heartbeat-results-' + now.strftime('%Y%m%dT%H%M%S') + '.json')
with dest.open('x') as stream:
    json.dump(report, stream, indent=2); stream.write('\n')
print(json.dumps({'receipt': str(dest.relative_to(repo)), 'selected_GO': {kind: item['checked'] for kind, item in progress.items()}, 'disk_free_gib': free, 'image_approved': False}))

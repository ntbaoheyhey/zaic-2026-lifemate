"""Record checked fixed-selection progress from one explicit owned snapshot."""
import argparse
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
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('snapshot', type=Path)
snapshot_path = parser.parse_args().snapshot.resolve()
assert snapshot_path.is_relative_to(repo / 'work/v27/live-v279-A')
snapshot = load(snapshot_path)
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
owned = load(bus / 'LANES.json')['lanes']['A']['accounts']
assert {row['account'] for row in snapshot} == set(owned)
assert all(row['complete'] and 0 <= (now - datetime.fromisoformat(row['time'])).total_seconds() < 1800 for row in snapshot)
sync_path = snapshot_path.parent / 'retained-snapshot-applied.json'
if sync_path.exists():
    sync = load(sync_path)
    assert sync['claims_sync'] == 'APPLIED_UNDER_SHARED_HELPER_LOCK'
    assert sync['snapshot_sha256'] == sha(snapshot_path) and sync['other_lane_claims_unchanged']
else:
    assert load(repo / 'work/v27/live-v279-A/latest.json')['summary'] == str(snapshot_path.relative_to(repo))
claims = {claim['job']: claim for claim in load(repo / 'outputs/handoff/kaggle-claims.json')['claims']}
counts = Counter(job['status'] for row in snapshot for job in row['jobs'])
terminal = []
observed = {job['job']: job['status'] for row in snapshot for job in row['jobs']}
for row in snapshot:
    for job in row['jobs']:
        claim = claims[job['job']]
        assert claim['account'] == row['account'] and claim['session'] == job['session']
        if job['status'] not in {'RUNNING', 'QUEUED'}:
            assert claim['status'] == 'done', 'Collect terminal job before recording'
            collection = repo / 'outputs/kaggle' / job['job'] / 'collected/collection.json'
            assert load(collection)['remote_status'] == job['status']
            terminal.append(job['job'])
progress, selected_jobs = {}, set()
for kind, release in (('S3', 'v27-s3'), ('S2', 'v26-s2-pre')):
    registry = repo / 'outputs/release' / release / 'qualification-rescue-v279/receipt.json'
    jobs = load(registry)['jobs']
    assert len(jobs) == 5
    entries = []
    for item in jobs:
        job = item['job']; selected_jobs.add(job)
        entry = {'job': job, 'account': item['account'], 'mode': item['mode'], 'shard': item['shard'],
                 'remote_status': observed.get(job, claims[job].get('last_remote_status'))}
        review_path = bus / 'C' / ('v27C-' + job + '.json')
        if review_path.exists():
            review = load(review_path)
            collection = repo / 'outputs/kaggle' / job / 'collected/collection.json'
            assert review['collection_sha256'] == sha(collection) and review['separate_checker']
            assert not review['full_parity_approved'] and not review['image_approved']
            entry.update(verdict=review['verdict'], checker=str(review_path.relative_to(repo)),
                         checker_sha256=sha(review_path), collection_sha256=sha(collection))
            if review['verdict'] == 'GO':
                entry['samples'] = review['samples']
                assert entry['samples'] == 317
                for field in ('p50', 'timeouts_at_50s', 'over_27_5s', 'notebook_execution'):
                    if field in review:
                        entry[field] = review[field]
        elif claims[job]['status'] == 'done':
            raise AssertionError('Run separate raw checker before recording selected collection')
        entries.append(entry)
    progress[kind] = {'checked': sum(entry.get('verdict') == 'GO' for entry in entries),
                      'total': 5, 'registry': str(registry.relative_to(repo)),
                      'registry_sha256': sha(registry), 'jobs': entries}
    full_path = bus / 'C' / f'v27C-{kind}-full-parity-v278.json'
    if full_path.exists():
        full = load(full_path)
        producer_path = repo / 'outputs/release' / release / 'parity-evidence-v278/summary.json'
        producer = load(producer_path)
        assert full['separate_checker'] and not full['image_approved']
        assert full['kind'] == kind and full['preparation_receipt_sha256'] == sha(registry)
        assert producer['preparation_receipt_sha256'] == sha(registry)
        assert sha(repo / full['parity_report']) == full['parity_sha256']
        assert sha(repo / producer['parity_report']) == producer['parity_sha256'] == full['parity_sha256']
        assert full['verdict'] == producer['verdict']
        progress[kind]['full_parity'] = {
            'verdict': full['verdict'], 'checker': str(full_path.relative_to(repo)),
            'checker_sha256': sha(full_path), 'parity_sha256': full['parity_sha256'],
            **{key: full[key] for key in ('p50_identical', 'p30_unexpected',
               'notebook_identical', 'timeouts_at_50s', 'T4_over_27_5s', 'timing_ship_gate_pass')},
        }
diagnostics = []
for job, claim in claims.items():
    if job in selected_jobs or claim['status'] != 'done' or not job.startswith(('v27b-s3-', 'v27b-s2pre-')):
        continue
    paths = [bus / 'C' / ('v27C-' + job + suffix) for suffix in ('.json', '-diagnostic-only.json')]
    paths = [path for path in paths if path.exists()]
    assert len(paths) <= 1
    for path in paths:
        review = load(path)
        collection = repo / 'outputs/kaggle' / job / 'collected/collection.json'
        assert review['job'] == job and review['separate_checker']
        assert not review['image_approved'] and not review['full_parity_approved']
        assert review['collection_sha256'] == sha(collection)
        diagnostics.append({'job': job, 'verdict': review['verdict'], 'selected': False,
                            'checker': str(path.relative_to(repo)), 'checker_sha256': sha(path),
                            'source_commit': review.get('source_commit')})
queue_path = bus / 'C/v27C-queued-selection-inspection-v279.json'
queue_review = None
if queue_path.exists():
    queue = load(queue_path)
    assert queue['verdict'] == 'GO' and queue['separate_checker'] and not queue['selection_changed']
    assert not queue['full_parity_approved'] and not queue['image_approved']
    queue_review = {'checker': str(queue_path.relative_to(repo)), 'checker_sha256': sha(queue_path)}
free = shutil.disk_usage(repo).free / 2**30
assert free >= 80
idle = [row for row in snapshot if not any(job['status'] in {'RUNNING', 'QUEUED'} for job in row['jobs'])]
observation_time = max(row['time'] for row in snapshot)
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines = lines[:next(index for index, line in enumerate(lines) if line.startswith('| Account'))]
lines = [line for line in lines if not line.startswith(('Diagnostic raw reviews:', 'Queue/source inspection:'))]
lines[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
def describe(kind):
    entries = progress[kind]['jobs']
    text = ', '.join(entry['job'] + ':' + ('CHECKER_' + entry['verdict'] if 'verdict' in entry else str(entry['remote_status'])) for entry in entries)
    full = progress[kind].get('full_parity')
    status = 'full parity pending' if full is None else (
        f'full parity {full["verdict"]}: P50 {full["p50_identical"]}/634, '
        f'P30 unexpected {full["p30_unexpected"]}, notebook {full["notebook_identical"]}/317, '
        f'timeout50 {full["timeouts_at_50s"]}, slowT4 {full["T4_over_27_5s"]}, '
        f'timing gate {full["timing_ship_gate_pass"]}')
    return f'{progress[kind]["checked"]}/5 raw identity GO; ' + text + '; fixed rescue registry unchanged; ' + status + '; raw/parity scope only; consult current production stage for image approval.'
for index, line in enumerate(lines):
    if line.startswith('LANES ownership verified;'):
        lines[index] = 'LANES ownership verified; only A accounts below. LB2A ' + ('present: independent leader review required' if (bus / 'LB2A.json').exists() else 'absent at' + now.strftime('%H:%M')) + '; no final model selected by this recorder.'
    elif line.startswith('S3 selected jobs:'):
        lines[index] = 'S3 selected jobs: ' + describe('S3')
    elif line.startswith('S2-pre selected:'):
        lines[index] = 'S2-pre selected: ' + describe('S2')
    elif line.startswith('S3 checked raw progress:'):
        lines[index] = 'S3 checked raw progress: ' + describe('S3')
    elif line.startswith('Latest heartbeat evidence:'):
        full_status = ', '.join(kind + '=' + value.get('full_parity', {}).get('verdict', 'PENDING') for kind, value in progress.items())
        lines[index] = f'Latest heartbeat evidence: {counts["RUNNING"]} RUNNING/{counts["QUEUED"]} QUEUED at{observation_time[11:16]}; {len(terminal)} terminal job(s) now collected. Selected S3={progress["S3"]["checked"]}/5, S2={progress["S2"]["checked"]}/5 raw identity GO; full parity {full_status}; current production stage records separate image approval.'
    elif line.startswith('Live A-account'):
        lines[index] = 'Live A-account claim/quota snapshot: ' + str(snapshot_path.relative_to(repo)) + '; bounded owned reads, not launch admission.'
    elif line.startswith('Idle A accounts:'):
        lines[index] = 'Idle A accounts: ' + ', '.join(f'{row["account"]} quota{row["quota_h"]:.3f}h' for row in idle) + '; reserve for checked swap/diagnosed repair, no duplicate active fixed selection; fresh complete admission required.'
    elif line.startswith('Disk free'):
        lines[index] = f'Disk free{free:.2f}GiB; floors80/95 for build-export-import; preserve protected artifacts and use fresh measured admission.'
if diagnostics:
    lines.append('Diagnostic raw reviews: ' + ', '.join(item['job'] + ':' + item['verdict'] for item in diagnostics) + '; excluded from selected aggregates, no image approval.')
if queue_review:
    lines.append('Queue/source inspection: C/v27C-queued-selection-inspection-v279.json verifies three original/rescue source pairs differ only in job ID; dated provider observations only. Fixed selection unchanged; no new launch/parity/image approval.')
lines += ['| Account | Latest owned claims | Quota h (VN observation) | Next job / prerequisite |', '|---|---|---:|---|']
for row in snapshot:
    jobs = ', '.join(job['job'] + (':COLLECTED' if claims[job['job']]['status'] == 'done' else ':' + job['status']) for job in row['jobs']) or '0'
    active = [job for job in row['jobs'] if job['status'] in {'RUNNING', 'QUEUED'}]
    next_step = 'Collect selected output then separate checker; originals diagnostic only' if any(job['job'] in selected_jobs for job in active) else 'Retain original terminal output as diagnostic only; preserve fixed selection'
    if not active:
        next_step = 'Checked swap/diagnosed repair reserve; full fresh admission required'
    if row['account'] == 'acc7':
        next_step = 'Short export reserve; below full6h parity cap plus1h, do not shorten cap'
    lines.append(f'| {row["account"]} | {jobs} | {row["quota_h"]:.3f} ({row["time"][11:16]}) | {next_step} |')
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
report = {'time': now.isoformat(), 'status': 'OWNED_SNAPSHOT_AND_CHECKED_SELECTED_PROGRESS',
          'snapshot': str(snapshot_path.relative_to(repo)), 'snapshot_sha256': sha(snapshot_path),
          'snapshot_status_counts': dict(counts), 'terminal_collected': terminal,
          'selected_raw_progress': progress, 'disk_free_gib': free, 'new_gpu_launch': False,
          'nonselected_diagnostic_checks': diagnostics, 'queue_source_inspection': queue_review,
          'full_parity_approved': {kind: value.get('full_parity', {}).get('verdict') == 'GO' for kind, value in progress.items()},
          'image_approved': False, 'NOW_sha256': sha(bus / 'V27-NOW.md')}
dest = repo / 'work/v27' / ('heartbeat-results-' + now.strftime('%Y%m%dT%H%M%S') + '.json')
with dest.open('x') as stream:
    json.dump(report, stream, indent=2); stream.write('\n')
(repo / 'work/v27/live-v279-A/latest.json').write_text(json.dumps({'summary': str(snapshot_path.relative_to(repo)), 'time': observation_time}, indent=2) + '\n')
print(json.dumps({'receipt': str(dest.relative_to(repo)), 'counts': dict(counts),
                  'selected_GO': {kind: value['checked'] for kind, value in progress.items()},
                  'terminal_collected': terminal, 'disk_free_gib': free, 'image_approved': False}))

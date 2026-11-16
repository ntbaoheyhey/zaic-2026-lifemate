"""Record checked queue rescue and prepared S2 operations, without final-model selection."""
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
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
receipt_paths = {key: bus / 'C' / name for key, name in {
    'plans': 'v27C-S2-rescue-plans-v279.json',
    'launches': 'v27C-S2-rescue-launches-v279.json',
    'operations': 'v27C-S2-operations-v279.json',
}.items()}
records = {key: load(path) for key, path in receipt_paths.items()}
assert all(row['verdict'] == 'GO' and row['separate_checker'] for row in records.values())
assert len(records['launches']['jobs']) == 2
assert records['operations']['raw_routing_checks'] == 10 and records['operations']['aggregate_routing_checks'] == 2
assert not (bus / 'v27-VK2.done').exists()
assert load(bus / 'A2B.json').get('final_llm') is None
latest = load(repo / 'work/v27/live-v279-A/latest.json')
snapshot_path = repo / latest['summary']
snapshot = load(snapshot_path)
assert all(row['complete'] for row in snapshot)
assert 0 <= (stamp - datetime.fromisoformat(latest['time'])).total_seconds() < 600
status_counts = Counter(job['status'] for row in snapshot for job in row['jobs'])
assert not set(status_counts) - {'RUNNING', 'QUEUED'}
candidate = load(bus / 'LB2A.json') if (bus / 'LB2A.json').exists() else None
free = shutil.disk_usage(repo).free / 2**30
assert free >= 80
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = stamp.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
changes = {
    'LANES ownership verified;': 'LANES ownership verified; only A accounts below. ' + (
        'LB2A present; independently verify candidate/export before rolling build.' if candidate else
        'LB2A absent at' + stamp.strftime('%H:%M') + '; retain scored S3 default until a checked replacement qualifies.'),
    'S2-pre:': 'S2-pre selected: original P30p0/P30p1 checked GO; notebook02/acc14 RUNNING; fixed P50p0-02/acc11 QUEUED and P50p1-02/acc6 RUNNING. Two rescues separately launch-checked GO; original P50-01 jobs stay diagnostic. Selection qualification-rescue-v279/receipt.json.',
    'New commands:': 'New commands: collect-qualification-v279.py JOB -> wait exit -> checker/qualification-v279s.py JOB; aggregate-qualification-v279s.py S3/S2 then --checker. S3 final C4 remains checker/s3-final-v279r.py. Exact instructions in README-v279-A-next.md.',
}
for index, line in enumerate(lines):
    for prefix, replacement in changes.items():
        if line.startswith(prefix):
            lines[index] = replacement
    if line.startswith('| acc6 |'):
        columns = line.split('|')
        columns[-2] = ' Collect/check selected S2 P50p1 at terminal; original S3 P30 is old-source diagnostic only '
        lines[index] = '|'.join(columns)
    if line.startswith('| acc7 |'):
        columns = line.split('|')
        columns[-2] = ' Short checked export reserve;3.609h below remaining full-parity cap plus1h; no cap reduction '
        lines[index] = '|'.join(columns)
    if line.startswith(('| acc2 |', '| acc3 |', '| acc10 |', '| acc15 |', '| acc19 |')):
        columns = line.split('|')
        columns[-2] = ' Preserve queued original; collect diagnostic output at terminal, never substitute for fixed rescue selection '
        lines[index] = '|'.join(columns)
notes = [
    'S2 queue rescue: complete original inventories91/22 entries confirmed>2h QUEUED without start; provider cause unknown. Fixed P50p0-02/acc11 and P50p1-02/acc6 were preregistered and source-checked484files/job; exact private input access8/8, no sharing changes; saved pushes independent GO with7/13 physical GPU-hours required incl reserve.',
    'S2 operations preparation: C/v27C-S2-operations-v279 GO;10 actual selected raw routes,2 aggregate routes,missing-parity exit2 leaves both contexts unchanged. Use seal-s2-v279.py -> checker/s2-seal-v279.py -> build-s2-final-v279.py -> run-k5-s2-final-v279.py then --checker after full parity and S3 build; all successful final paths unexecuted.',
    'S2 remaining preparation: exact CPU3/export/archive/static/content/final C4 adaptation still required. No S2 seal/image/archive approval. Preserved generator attempt01 and one corrected attempt02; no inference/model changes.',
    f'Latest heartbeat evidence: {status_counts["RUNNING"]} RUNNING/{status_counts["QUEUED"]} QUEUED; no terminal selected job. S3 and S2 remain2/5 selected raw jobs checked. Sole idleacc7 quota3.609h cannot cover a full remaining job+reserve. Disk{free:.2f}GiB.',
]
at = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
lines[at:at] = notes
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
target = repo / 'work/v27' / ('heartbeat-results-' + stamp.strftime('%Y%m%dT%H%M%S') + '.json')
report = {'time': stamp.isoformat(), 'status': 'CHECKED_PROGRESS_NO_SHIP_APPROVAL',
    'receipts': {key: {'path': str(path.relative_to(repo)), 'sha256': sha(path)} for key, path in receipt_paths.items()},
    'snapshot': str(snapshot_path.relative_to(repo)), 'snapshot_sha256': sha(snapshot_path),
    'status_counts': dict(status_counts), 'disk_free_gib': free, 'LB2A_present': bool(candidate),
    'fixed_S2_rescue_jobs': [row['job'] for row in records['launches']['jobs']],
    'model_selection_changed': False, 'source_changed': False, 'ship_approved': False,
    'readme_sha256': sha(repo / 'work/v27/README-v279-A-next.md'),
    'NOW_sha256': sha(bus / 'V27-NOW.md')}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'status': report['status'], 'receipt': str(target.relative_to(repo)),
    'status_counts': dict(status_counts), 'disk_free_gib': free, 'LB2A_present': bool(candidate)}))

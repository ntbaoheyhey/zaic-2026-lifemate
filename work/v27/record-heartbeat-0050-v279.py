"""Publish exact independent storage review and fresh owned qualification state."""
import json
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from storage_clone_v279 import digest

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
work = repo / 'work/v27'
load = lambda path: json.loads(path.read_text())
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
out = work / 's2-asr-clone-v279'
post = load(out / 'postcheck.json')
assert post['verdict'] == 'GO' and post['separate_checker'] and not post['image_approved']
assert post['plan_sha256'] == digest(out / 'plan.json')
assert post['execution_sha256'] == digest(out / 'execution.json')
assert len(post['model_paths_rehashed']) == 80 and post['original_metadata_preserved']
execution = load(out / 'execution.json')
assert not execution['removed_artifact_paths'] and not execution['source_data_or_metadata_mutated']
actual_gain = execution['observed_free_delta_bytes'] / 2**30
latest = load(work / 'live-v279-A/latest.json')
snapshot_path = repo / latest['summary']
snapshot = load(snapshot_path)
assert 0 <= (now - datetime.fromisoformat(latest['time'])).total_seconds() < 600
assert all(row['complete'] for row in snapshot)
assert {row['account'] for row in snapshot} == set(load(bus / 'LANES.json')['lanes']['A']['accounts'])
counts = Counter(job['status'] for row in snapshot for job in row['jobs'])
assert not set(counts) - {'RUNNING', 'QUEUED'}, 'Collect terminal outputs before bookkeeping'
assert not (bus / 'LB2A.json').exists(), 'Review any new leader first'
assert load(bus / 'A2B.json').get('final_llm') is None
assert not (repo / 'outputs/handoff/disk-cleanup.lockdir').exists()
progress = {}
for kind, release in (('S3', 'v27-s3'), ('S2', 'v26-s2-pre')):
    registry = repo / 'outputs/release' / release / 'qualification-rescue-v279/receipt.json'
    jobs = load(registry)['jobs']
    checked = []
    for job in jobs:
        review = bus / 'C' / ('v27C-' + job['job'] + '.json')
        if review.exists():
            assert load(review)['verdict'] == 'GO' and not load(review)['full_parity_approved']
            checked.append({'job': job['job'], 'receipt_sha256': digest(review)})
    progress[kind] = {'checked': len(checked), 'total': len(jobs), 'receipts': checked, 'registry_sha256': digest(registry)}
assert progress['S3']['checked'] == progress['S2']['checked'] == 2
review_path = bus / 'C/v27C-S2-ASR-storage-clone-v279.json'
with review_path.open('xb') as stream:
    stream.write((out / 'postcheck.json').read_bytes())
assert digest(review_path) == digest(out / 'postcheck.json')
free = shutil.disk_usage(repo).free / 2**30
assert free >= 95
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
for index, line in enumerate(lines):
    if line.startswith('LANES ownership verified;'):
        lines[index] = 'LANES ownership verified; only A accounts below. LB2A absent at' + now.strftime('%H:%M') + '; retain scored S3 default until a checked replacement qualifies.'
    if line.startswith('Latest heartbeat evidence:'):
        lines[index] = f'Latest heartbeat evidence: {counts["RUNNING"]} RUNNING/{counts["QUEUED"]} QUEUED at00:43; no terminal job. S3/S2 remain2/5 selected raw jobs checked. Onlyacc7 idle with3.609h, below6h cap+1h reserve. Disk{free:.2f}GiB.'
    if line.startswith('Disk free'):
        lines[index] = f'Disk free{free:.2f}GiB; floors80/95 for build-export-load. Checked metadata-preserving S2 ASR clone increased observed free space by{actual_gain:.4f}GiB; S1b clone conversion gained0. Recheck actual free space before every build/export/import.'
    if line.startswith('S2 ASR storage plan NO-GO:'):
        lines[index] = 'Historical00:39 S2 hardlink plan NO-GO: os.listxattr unavailable, then native xattr found different provenance. Both failed before mutation; no third hardlink retry. A distinct metadata-preserving native clone subsequently passed separate checks; see latest storage line.'
    if line.startswith('| acc6 |'):
        parts = line.split('|'); parts[-2] = ' Collect/check selected S2 P50p1 at terminal; original S3 P30 is old-source diagnostic only '; lines[index] = '|'.join(parts)
    if line.startswith('| acc7 |'):
        parts = line.split('|'); parts[-2] = ' Short export reserve only; quota below full parity cap plus1h; do not reduce caps '; lines[index] = '|'.join(parts)
    if line.startswith(('| acc2 |', '| acc3 |', '| acc10 |', '| acc15 |', '| acc19 |')):
        parts = line.split('|'); parts[-2] = ' Original attempt RUNNING; terminal output diagnostic only; keep fixed selected rescue '; lines[index] = '|'.join(parts)
at = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
lines[at:at] = [f'S2 ASR storage00:48: C/v27C-S2-ASR-storage-clone-v279 GO,80 model paths rehashed before/after, exact mode/mtime/flags/xattr/ACL preserved, S3 canonical unchanged,16 image IDs/2 archives unchanged. Four S2 paths share a distinct APFS clone inode; observed free-space increase{actual_gain:.4f}GiB. No inference/model data change, no C4/image approval; candidate temporary path removed. Native clone application is complete; never rerun it.']
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
report = {'time': now.isoformat(), 'status': 'CHECKED_METADATA_PRESERVING_STORAGE_AND_OWNED_REFRESH',
          'snapshot': str(snapshot_path.relative_to(repo)), 'snapshot_sha256': digest(snapshot_path),
          'status_counts': dict(counts), 'selected_raw_progress': progress,
          'storage_checker': str(review_path.relative_to(repo)), 'storage_checker_sha256': digest(review_path),
          'execution_sha256': digest(out / 'execution.json'), 'observed_free_delta_gib': actual_gain,
          'disk_free_gib': free, 'source_inference_changed': False, 'model_loaded': False,
          'Docker_mutated': False, 'public_files_modified': False, 'final_llm_selected': False,
          'image_approved': False, 'NOW_sha256': digest(bus / 'V27-NOW.md')}
receipt = work / ('heartbeat-results-' + now.strftime('%Y%m%dT%H%M%S') + '.json')
with receipt.open('x') as stream:
    json.dump(report, stream, indent=2); stream.write('\n')
with (repo / 'outputs/cleanup/ledger.jsonl').open('a') as stream:
    stream.write(json.dumps({'time': now.isoformat(), 'session': 'V27', 'freed_gib': actual_gain,
                            'measurement': 'Observed live free-space delta during replacement', 'df_after_gib': free,
                            'items': ['Four S2 ASR paths on an independent metadata-preserving APFS clone'],
                            'removed_artifact_paths': [], 'receipt': str(review_path.relative_to(repo))}) + '\n')
print(json.dumps({'receipt': str(receipt.relative_to(repo)), 'counts': dict(counts), 'observed_free_delta_gib': actual_gain,
                  'disk_free_gib': free, 'selected_GO': {kind: value['checked'] for kind, value in progress.items()}, 'image_approved': False}))

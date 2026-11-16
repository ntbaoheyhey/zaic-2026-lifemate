"""Record the completed approved exception without implying reclaimed capacity."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
bus = root / 'outputs/handoff/v22'
folder = root / 'work/v27/c720-approved-tar-cleanup-v279'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
check = load(folder / 'result-check.json')
assert check['verdict'] == 'GO' and check['namespace_deletion_complete']
assert check['images_preserved'] == 17 and check['S2_archive_preserved']
approval = load(folder / 'approval.json')
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
free = shutil.disk_usage(root).free / 2**30
record = {'time': now, 'status': 'USER_APPROVED_EXACT_TWO_TARS_REMOVED_CAPACITY_DEFERRED',
          'approved_paths': approval['approved_paths'], 'approval': str((folder / 'approval.json').relative_to(root)),
          'approval_sha256': sha(folder / 'approval.json'), 'checker': str((folder / 'result-check.json').relative_to(root)),
          'checker_sha256': sha(folder / 'result-check.json'), 'free_gib_observed': free,
          'storage_admission': False, 'blocker': 'Claude VM retains read-only handles; user asked to close their session. No process stopped.',
          'B_action': 'Preserve B ownership; complete c720 export metadata/checker and publish GO when verified.'}
for name in ('A2LB.json', 'A2B.json'):
    path = bus / name
    doc = load(path)
    assert not doc.get('final_llm')
    doc.pop('storage_decision_pending', None)
    doc['storage_exception'] = record
    doc['time'] = now
    path.write_text(json.dumps(doc, indent=2) + '\n')
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = now + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
lines = [line for line in lines if not line.startswith(('Approved storage exception:', 'Disk free'))]
index = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
lines.insert(index, 'Approved storage exception: exactly two failed S1/S1b tars removed under explicit user approval;17 images and S2 tar preserved; work/v27/c720-approved-tar-cleanup-v279/result-check.json GO. Claude read handles defer reclamation; user asked to close their session. No other deletion allowed.')
lines.insert(index + 1, f'Disk free{free:.2f}GiB; measured capacity insufficient for c720 download/build/export projection; preserve80/95GiB floors. Do not repeat deletion/trim or stop Claude without user action.')
for i, line in enumerate(lines):
    if line.startswith('| acc'):
        fields = line.split('|')
        fields[-2] = ' c720 qualification after export GO, checked plans and fresh full admission; no launch yet '
        lines[i] = '|'.join(fields)
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
print(json.dumps(record))

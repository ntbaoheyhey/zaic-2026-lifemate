"""Record completed preparation without promoting a missing image or archive."""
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
prepared = load(bus / 'C/v27C-S3-C4-operations-prepared.json')
assert prepared['verdict'] == 'GO' and prepared['separate_checker'] and not prepared['ship_approved']
assert len(prepared['classification_boundary_checks']) == 13
assert all(p['exit_code'] == 2 and p['mutated'] is False for p in prepared['missing_prerequisite_checks'])
for name, pin in prepared['scripts'].items():
    assert sha(repo / 'work/v27/checker' / name) == pin
interface = load(bus / 'C/v27C-A2B-active-v279.json')
assert interface['verdict'] == 'GO' and not interface['final_llm_selected'] and not interface['ship_approved']
for name, pin in interface['evidence'].items():
    assert sha(repo / name) == pin
assert hashlib.md5((repo / 'research/lifemate/codex-v27-single.md').read_bytes()).hexdigest() == 'd39bdb954c184ad13b90953651b429c0'
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
path = bus / 'V27-NOW.md'
lines = path.read_text().splitlines()
lines[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
lines = [line for line in lines if not line.startswith(('C4 preparation', 'Active A2B plan', 'Disk free'))]
at = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
lines[at:at] = [
    'Active A2B plan: corrected S3 hand06:00/model freeze18:00/tar18:30-or21:30/hard22:00; public budget pointer belongs to B. Separate v27C-A2B-active-v279 GO; model selection remains unset.',
    'C4 preparation: s3-content-v279.py and s3-final-v279.py compiled; separate preparation checker GO on13 classification boundaries and2 missing-artifact guards. Successful real archive paths unexecuted; no C4/image approval. Commands/manual-review schema in current README.',
    f'Disk free{shutil.disk_usage(repo).free/2**30:.2f}GiB; floors80/95 for build-export-load; all protected artifacts retained.',
]
candidate = bus / 'LB2A.json'
for i, line in enumerate(lines):
    if line.startswith('LANES ownership verified;'):
        lines[i] = ('LANES ownership verified; reviewer metadata preserved. Only A accounts appear below. LB2A: '
                    + ('present; review exact checked leader before adoption.' if candidate.exists() else 'absent at' + now.strftime('%H:%M') + '; retain checked S3 default.'))
path.write_text('\n'.join(lines) + '\n')
print(json.dumps({'time': now.isoformat(), 'prepared_scripts_verified': len(prepared['scripts']),
                  'active_interface_checker': 'GO', 'LB2A_present': candidate.exists(),
                  'archive_approved': False, 'free_gib': shutil.disk_usage(repo).free/2**30}))

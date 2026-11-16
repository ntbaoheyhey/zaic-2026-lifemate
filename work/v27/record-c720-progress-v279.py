"""Record checked c720 preparation without selecting the final model."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
bus = root / 'outputs/handoff/v22'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
proofs = {}
for kind in ('intake', 'source'):
    p = bus / f'C/v27C-c720-{kind}-v279.json'
    data = load(p)
    assert data['verdict'] == 'GO' and data['separate_checker']
    assert not data['image_approved'] and not data['final_llm_selected']
    proofs[kind] = {'path': str(p.relative_to(root)), 'sha256': sha(p), 'scope': data['scope']}
intake = load(root / proofs['intake']['path'])
source = load(root / proofs['source']['path'])
assert sha(root / intake['proposal_snapshot']) == intake['proposal_sha256']
assert sha(root / 'outputs/release/v27-g1d-c720/source-preparation-v279/source/release.json') == source['source_release_sha256']
current = load(bus / 'LB2A.json')
assert current['candidate_job'] == intake['candidate_job']
assert current['sha256'] == intake['public_sha256'] and current['public_score'] == 58.33
record = {
    'time': now.isoformat(), 'candidate_job': current['candidate_job'],
    'public_score': 58.33, 'public_sha256': current['sha256'],
    'checkpoint': 'v26a-g1d-final-01/fit/checkpoints/c00000720',
    'stage': 'C720_INTAKE_SOURCE_GO_DOSSIER_AND_EXPORT_PENDING',
    'source_commit': source['source_commit'], 'source_release_sha256': source['source_release_sha256'],
    'proofs': proofs, 'export_job': current['export_job'],
    'export_status_reported_by_B': current['export_status'],
    'export_status_observed_at': current.get('export_status_observed_at'),
    'models_downloaded': False, 'parity_approved': False, 'image_approved': False,
    'final_llm_selected': False,
    'next': 'Complete c720 reproduction; await B export GO, verify local weights and storage, prepare and check new parity jobs before one launch.'}
training_check = bus / 'C/v27C-c720-training-dossier-v279.json'
if training_check.exists():
    training = load(training_check)
    assert training['verdict'] == 'GO' and training['separate_checker']
    assert not training['complete_attachable'] and not training['export_approved']
    folder = root / 'outputs/release/v27-g1d-c720/training-dossier-v279'
    assert training['draft_sha256'] == sha(folder / 'draft.json')
    assert training['manifest_sha256'] == sha(folder / 'manifest.json')
    record['training_ancestry'] = {'checker': str(training_check.relative_to(root)),
                                  'sha256': sha(training_check), 'stages': 13,
                                  'input_pins': 1334, 'complete_attachable': False}
    record['stage'] = 'C720_INTAKE_SOURCE_TRAINING_ANCESTRY_GO_EXPORT_AND_FULL_DOSSIER_PENDING'
for name in ('A2LB.json', 'A2B.json'):
    p = bus / name
    doc = load(p)
    assert not doc.get('final_llm')
    doc['rolling_candidate'] = record
    doc['time'] = now.isoformat()
    p.write_text(json.dumps(doc, indent=2) + '\n')
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
lines = [line for line in lines if not line.startswith('Rolling candidate c720:')]
for i, line in enumerate(lines):
    if line.startswith('BEST scored default'):
        lines[i] = 'Historical default57.65 G1d-first c360/S3 remains NO-GO. Active rolling candidate c720 score58.33 has intake/source GO only; final_llm unset until18:00.'
    elif line.startswith('LANES ownership verified;'):
        lines[i] = 'LANES ownership verified; A accounts only. c720 proposal independently bound; actual export/parity/image approval still required.'
    elif line.startswith('Next: monitor LB2A'):
        lines[i] = 'Next: complete c720 dossier/export intake and new qualification; read LB2A each heartbeat. S2 spare already handed; final P50 request to B after18:00 selection/seal.'
index = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
lines.insert(index, 'Rolling candidate c720: public58.33,0timeout50/62slowT4; C/v27C-c720-intake-v279.json and C/v27C-c720-source-v279.json GO,484 unchanged VK2 source files; release root outputs/release/v27-g1d-c720. Export B-owned acc21 awaiting result GO; no local weights/parity/image approval.')
if 'training_ancestry' in record:
    lines[index] += ' Training ancestry separately checked13 stages/1334input pins; full export/content attachment pending.'
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
target = root / 'work/v27' / ('c720-progress-' + now.strftime('%Y%m%dT%H%M%S') + '.json')
assert not target.exists()
target.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({'receipt': str(target.relative_to(root)), 'stage': record['stage']}))

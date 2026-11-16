"""Reconcile A-owned shipping interfaces from checked qualification evidence."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
statuses = {}
for kind in ('S3', 'S2'):
    path = bus / f'C/v27C-{kind}-full-parity-v278.json'
    data = load(path)
    assert data['separate_checker'] and sha(repo / data['parity_report']) == data['parity_sha256']
    statuses[kind] = {key: data[key] for key in ('verdict', 'p50_identical', 'p30_unexpected',
        'notebook_identical', 'timeouts_at_50s', 'T4_over_27_5s', 'timing_ship_gate_pass')}
    statuses[kind].update(checker=str(path.relative_to(repo)), checker_sha256=sha(path))
assert statuses['S3']['verdict'] == 'NO-GO' and statuses['S2']['verdict'] == 'GO'
diagnostic_path = bus / 'C/v27C-selected-S3-diagnosis-v279.json'
diagnosis = load(diagnostic_path)
assert diagnosis['separate_checker'] and not diagnosis['selection_changed']
assert diagnosis['p50_difference_reasons'] == {'hard_timeout': 1, 'model_unavailable': 53}
assert len(diagnosis['p30_unexpected']) == 58 and len(diagnosis['notebook_differences']) == 1
assert sum(not row['P50_equals_scored_reference'] for row in diagnosis['p30_unexpected']) == 53
statuses['S3']['diagnosis'] = str(diagnostic_path.relative_to(repo))
statuses['S3']['diagnosis_sha256'] = sha(diagnostic_path)
seal_path = bus / 'C/v27C-S2-seal-v279.json'
seal = load(seal_path)
assert seal['verdict'] == 'GO' and seal['separate_checker']
assert seal['release_sha256'] == sha(repo / 'outputs/release/v26-s2-pre/context-v279/release.json')
statuses['S2'].update(seal_checker=str(seal_path.relative_to(repo)), seal_checker_sha256=sha(seal_path),
                      release_sha256=seal['release_sha256'])
build = repo / 'outputs/release/v26-s2-pre/final-build-v279'
stage = 'BUILDING'
if (build / 'image.json').exists():
    image = load(build / 'image.json')
    assert image['release_sha256'] == seal['release_sha256']
    statuses['S2']['image_id'] = image['image_id']
    stage = image['status']
if (bus / 'C/v27C-S2-final-output-contract-v279.json').exists():
    contract = load(bus / 'C/v27C-S2-final-output-contract-v279.json')
    assert contract['verdict'] == 'GO' and contract['image_id'] == statuses['S2']['image_id']
    stage = 'FINAL_K5_K5B_PRODUCER_CHECKER_GO_CPU3_PENDING'
if (build / 'cpu3-run.json').exists():
    cpu = load(build / 'cpu3-run.json')
    assert cpu['image_id'] == statuses['S2']['image_id']
    stage = 'CPU3_' + cpu['status'].upper() + '_INDEPENDENT_REVIEW_REQUIRED'
    statuses['S2']['CPU3_started_at'] = cpu['started_at']
    statuses['S2']['CPU3_container'] = cpu['job']
if (bus / 'C/v27C-S2-cpu3-independent-review.json').exists():
    cpu_checked = load(bus / 'C/v27C-S2-cpu3-independent-review.json')
    assert cpu_checked['verdict'] == 'GO' and cpu_checked['image_id'] == statuses['S2']['image_id']
    stage = 'CPU3_INDEPENDENT_GO_ARCHIVE_PENDING'
statuses['S2']['stage'] = stage
statuses['S2']['C4_GO'] = False
statuses['S2']['uploadable'] = False
for name in ('A2LB.json', 'A2B.json'):
    path = bus / name
    document = load(path)
    assert not document.get('final_llm')
    document['shipping_qualification'] = {'time': now.isoformat(), **statuses}
    if name == 'A2LB.json':
        document['time'] = now.isoformat()
        document['current_default']['shipping_status'] = 'S3_NO_GO; final_llm remains unset until18:00'
        document['account_loans']['reason'] = 'All A qualification jobs collected; no transfer granted. A capacity reserved for independently admitted checked leader or diagnosed repair.'
        document['final_parity_file']['status'] = 'NOT_READY'
    path.write_text(json.dumps(document, indent=2) + '\n')
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
lines = [line for line in lines if not line.startswith(('Current S2 production stage:', 'Selected S3 diagnosis:', 'Mon04:00 S3 seal milestone:'))]
index = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
new = [f'Current S2 production stage: {stage}; sealed release{seal["release_sha256"]}; no C4/ship approval.',
       'Selected S3 diagnosis: C/v27C-selected-S3-diagnosis-v279.json independently accounts for all54 P50 mismatches (1 timeout+53 unavailable),58 P30 unexpected cases (53 failed-P50 baseline+5 independent deadline prefixes),and1 notebook timeout boundary mismatch. No selection/source/gate change; S3 NO-GO.']
if now >= datetime(2026, 11, 16, 4, tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')):
    new.append('Mon04:00 S3 seal milestone: MISSED; full qualification NO-GO, no seal/build permitted. Independently qualified S2 fallback progressing under its own gates;06:00 S3 hand remains blocked.')
lines[index:index] = new
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
record = {'time': now.isoformat(), 'shipping_qualification': statuses,
          'disk_free_gib': shutil.disk_usage(repo).free / 2**30,
          'final_llm_selected': False, 'B_files_changed': False, 'image_approved': False,
          'interface_sha256': {name: sha(bus / name) for name in ('A2LB.json', 'A2B.json', 'V27-NOW.md')}}
target = repo / ('work/v27/ship-transition-' + now.strftime('%Y%m%dT%H%M%S') + '.json')
with target.open('x') as stream:
    json.dump(record, stream, indent=2)
    stream.write('\n')
print(json.dumps({'receipt': str(target.relative_to(repo)), 'S2_stage': stage, 'disk_free_gib': record['disk_free_gib']}))

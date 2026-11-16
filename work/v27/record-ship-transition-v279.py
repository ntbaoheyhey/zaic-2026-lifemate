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
    statuses['S2']['CPU3_checker'] = 'outputs/handoff/v22/C/v27C-S2-cpu3-independent-review.json'
    statuses['S2']['CPU3_checker_sha256'] = sha(bus / 'C/v27C-S2-cpu3-independent-review.json')
if (build / 'export-active.json').exists():
    active_export = load(build / 'export-active.json')
    statuses['S2']['export_started_at'] = active_export['time']
    statuses['S2']['export_pid'] = active_export['pid']
    stage = 'K2_EXPORT_OR_PRODUCER_K3_ACTIVE'
if (build / 'archive-receipt.json').exists():
    archive = load(build / 'archive-receipt.json')
    assert archive['image_id'] == statuses['S2']['image_id']
    assert (repo / archive['archive']).stat().st_size == archive['bytes']
    statuses['S2']['archive'] = {key: archive[key] for key in ('archive', 'bytes', 'md5', 'sha256')}
    stage = 'ARCHIVE_EXPORTED_PRODUCER_K3_PENDING'
    if (build / 'portal-static-check.json').exists():
        k3 = load(build / 'portal-static-check.json')
        if k3.get('archive_sha256') == archive['sha256'] and k3.get('archive_md5') == archive['md5']:
            assert k3['verdict'] == 'PASS'
            stage = 'PRODUCER_K3_PASS_INDEPENDENT_ARCHIVE_REVIEW_PENDING'
statuses['S2']['C4_GO'] = False
statuses['S2']['uploadable'] = False
c4_path = bus / 'C/v27C-S2-final-v279.json'
if c4_path.exists():
    c4 = load(c4_path)
    assert c4['verdict'] == 'GO' and c4['separate_checker'] and not c4['final_llm_selected']
    assert c4['image_id'] == statuses['S2']['image_id']
    assert c4['release_sha256'] == seal['release_sha256']
    assert all(c4[key] == statuses['S2']['archive'][key] for key in ('archive', 'bytes', 'md5', 'sha256'))
    assert c4['P50_identical'] == 634 and c4['P30_unexplained'] == 0 and c4['notebook_identical'] == 317
    statuses['S2'].update(C4_GO=True, uploadable=True, scope='S2 fallback only; final_llm selection remains18:00',
                          C4_checker=str(c4_path.relative_to(repo)), C4_checker_sha256=sha(c4_path))
    stage = 'S2_FALLBACK_READY_C4_GO'
handoff_path = build / 'fallback-chat-handoff-v279.json'
if handoff_path.exists():
    handoff = load(handoff_path)
    assert statuses['S2']['C4_GO'] and handoff['status'] == 'FALLBACK_TAR_LINK_HANDED_IN_CHAT'
    assert handoff['C4_sha256'] == sha(c4_path)
    assert all(handoff[key] == c4[key] for key in ('archive', 'bytes', 'md5', 'sha256', 'image_id'))
    assert not handoff['final_llm_selected']
    statuses['S2'].update(chat_handoff=str(handoff_path.relative_to(repo)), chat_handoff_sha256=sha(handoff_path))
    stage = 'S2_FALLBACK_LINK_HANDED_C4_GO'
statuses['S2']['stage'] = stage
milestone_path = bus / 'v27-S3-0600-missed-v279.json'
milestone = None
notice_path = bus / 'v27-S3-0600-notice-v279.json'
notice = None
if now >= datetime(2026, 11, 16, 6, tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')):
    assert statuses['S3']['verdict'] == 'NO-GO'
    assert not (bus / 'C/v27C-S3-final-v279.json').exists()
    if milestone_path.exists():
        milestone = load(milestone_path)
        assert milestone['status'] == 'MISSED_BLOCKED_BY_FULL_PARITY_NO_GO'
        assert milestone['S3_checker_sha256'] == statuses['S3']['checker_sha256']
    else:
        milestone = {
            'observed_at': now.isoformat(), 'due': '2026-11-16T06:00:00+07:00',
            'item': 'S3 fallback tar handed with C4 GO',
            'status': 'MISSED_BLOCKED_BY_FULL_PARITY_NO_GO',
            'S3_checker': statuses['S3']['checker'], 'S3_checker_sha256': statuses['S3']['checker_sha256'],
            'P50_identical': statuses['S3']['p50_identical'], 'P30_unexpected': statuses['S3']['p30_unexpected'],
            'notebook_identical': statuses['S3']['notebook_identical'], 'timeouts_at_50s': statuses['S3']['timeouts_at_50s'],
            'S2_state': stage, 'S2_chat_handoff': statuses['S2'].get('chat_handoff'),
            'S2_chat_handoff_sha256': statuses['S2'].get('chat_handoff_sha256'),
            'user_notice': 'Required in this heartbeat final; not recorded as sent in advance',
            'final_llm_selected': False, 'retry_authorized_by_this_record': False,
        }
        with milestone_path.open('x') as stream:
            json.dump(milestone, stream, indent=2)
            stream.write('\n')
    if notice_path.exists():
        notice = load(notice_path)
        assert notice['status'] == 'MISSED_MILESTONE_REPORTED_IN_CHAT'
        assert notice['milestone_sha256'] == sha(milestone_path)
        assert notice['repeat_notice_required'] is False
for name in ('A2LB.json', 'A2B.json'):
    path = bus / name
    document = load(path)
    assert not document.get('final_llm')
    document['shipping_qualification'] = {'time': now.isoformat(), **statuses}
    if milestone is not None:
        document.setdefault('calendar_events', {})['S3_hand_0600'] = {
            'receipt': str(milestone_path.relative_to(repo)), 'sha256': sha(milestone_path),
            'due': milestone['due'], 'status': milestone['status'],
        }
        if notice is not None:
            document['calendar_events']['S3_hand_0600'].update(
                notice_receipt=str(notice_path.relative_to(repo)), notice_sha256=sha(notice_path),
                repeat_notice_required=False)
    if name == 'A2LB.json':
        document['time'] = now.isoformat()
        document['current_default']['shipping_status'] = 'S3_NO_GO; final_llm remains unset until18:00'
        document['account_loans']['reason'] = 'All A qualification jobs collected; no transfer granted. A capacity reserved for independently admitted checked leader or diagnosed repair.'
        document['final_parity_file']['status'] = 'NOT_READY'
    path.write_text(json.dumps(document, indent=2) + '\n')
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
lines = [line for line in lines if not line.startswith(('Current S2 production stage:', 'Selected S3 diagnosis:', 'Mon04:00 S3 seal milestone:', 'Mon06:00 S3 hand milestone:', 'Active local CPU3:', 'S2 CPU3 completed:'))]
index = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
approval = 'C4 GO for exact S2 fallback; final_llm remains unset.' if statuses['S2']['C4_GO'] else 'no C4/ship approval.'
new = [f'Current S2 production stage: {stage}; sealed release{seal["release_sha256"]}; {approval}',
       'Selected S3 diagnosis: C/v27C-selected-S3-diagnosis-v279.json independently accounts for all54 P50 mismatches (1 timeout+53 unavailable),58 P30 unexpected cases (53 failed-P50 baseline+5 independent deadline prefixes),and1 notebook timeout boundary mismatch. No selection/source/gate change; S3 NO-GO.']
if 'CPU3_checker' in statuses['S2']:
    new.append('S2 CPU3 completed: driver exit0,3/3 real offline samples; independent checker GO reexecutes9 ToolEnv calls and verifies restored VM,exact image,readonly input. Do not rerun CPU3; see current archive/C4 stage above.')
if now >= datetime(2026, 11, 16, 4, tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')):
    s2_state = 'S2 fallback C4 GO; see recorded chat handoff.' if statuses['S2']['C4_GO'] else 'S2 fallback progressing under its own gates.'
    new.append('Mon04:00 S3 seal milestone: MISSED; full qualification NO-GO, no seal/build permitted. ' + s2_state)
if milestone is not None:
    reported = ' Already reported in chat; do not repeat the same notice.' if notice is not None else ''
    new.append('Mon06:00 S3 hand milestone: MISSED; full parity NO-GO580/634,P30unexpected58,notebook316/317,5timeout50;no S3 C4 or handoff. S2 spare already handed/C4 GO; no early final_llm. Receipt v27-S3-0600-missed-v279.json.' + reported)
lines[index:index] = new
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
record = {'time': now.isoformat(), 'shipping_qualification': statuses,
          'disk_free_gib': shutil.disk_usage(repo).free / 2**30,
          'final_llm_selected': False, 'B_files_changed': False, 'image_approved': statuses['S2']['C4_GO'],
          'interface_sha256': {name: sha(bus / name) for name in ('A2LB.json', 'A2B.json', 'V27-NOW.md')}}
target = repo / ('work/v27/ship-transition-' + now.strftime('%Y%m%dT%H%M%S') + '.json')
with target.open('x') as stream:
    json.dump(record, stream, indent=2)
    stream.write('\n')
print(json.dumps({'receipt': str(target.relative_to(repo)), 'S2_stage': stage, 'disk_free_gib': record['disk_free_gib']}))

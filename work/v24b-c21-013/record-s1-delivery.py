"""Record the completed in-chat S1 delivery without altering sealed evidence."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from autopilot_state import locked
from lifemate.run_io import atomic_json
from v22_results import append_results

BUS = Path('outputs/handoff/v22')
S1 = Path('outputs/release/v24-solution1-c21-013')
time = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda p: json.loads(Path(p).read_text())
go = load(S1 / 's1-go-intake.json')
verdict = load(BUS / 'C2B.json')['tar_verdict']
assert verdict['status'] == 'GO' and verdict['tar_go']
assert go['C_report_sha256'] == sha(verdict['report'])
assert go['sha256'] == verdict['sha256']
assert not (BUS / 'v24B-B12.done').exists()
protected = {str(p): sha(p) for p in [
    BUS / 'v24B-B11.done', S1 / 's1-ready-receipt.json',
    S1 / 'release.json', S1 / 'SUBMIT.md', S1 / 'CHECKSUMS.txt',
    S1 / 'parity.json', S1 / 'finish-watch.json',
]}
delivery_text = f'''# S1 delivery after C GO

Delivered in this chat on Sunday 15 November 2026, before the 09:00 VN deadline.
C issued exact-archive GO at {verdict['time']}; B independently rehashed the archive
at {go['time']}. This addendum records completion of the pending review described
in the preserved SUBMIT.md. It changes no archive, image, source or qualification.

- Archive: {go['archive']}
- Size: 15,754,351,656 bytes / 14.672383346 GiB.
- MD5: {go['md5']}
- SHA256: {go['sha256']}
- Image: {go['image_id']}
- Source: {go['source_commit']}
- C report: {verdict['report']}
- C report SHA256: {go['C_report_sha256']}

P50 matches all 634 research predictions. P30 has 595 identical predictions and
39 independently verified deadline prefixes, with zero unexplained differences.
Notebook predictions match 317/317; exact-image offline CPU smoke passes 3/3.
No RTX 5090 timing or separately scored production P30 accuracy is claimed.

The user received the absolute archive path, size, MD5, parity evidence and the
recommendation to use Sunday's one Docker test for the safety package and an
organiser-machine execution check. Monday has one test for the final image.
The user uploads the unchanged archive to Drive, shares Anyone with the link,
and submits its link and MD5 to the portal, following the preserved SUBMIT.md.
Private Kaggle resources must stay shared with Zalo AI Challenge 2026.
No user upload or portal outcome has been reported. Record it in
B2A.s1_portal_test when available; any organiser failure takes first priority.
'''
document = S1 / 'S1-DELIVERY.md'
with document.open('x') as handle:
    handle.write(delivery_text)
record = {
    **go, 'time': time, 'status': 'C_GO_USER_HANDOFF_COMPLETE',
    'step': 'B12', 'delivered_in_chat': True,
    'delivery_channel': 'current chat commentary, repeated in final answer',
    'delivery_document': str(document), 'delivery_document_sha256': sha(document),
    'p50_identical': 634, 'p30_identical': 595, 'p30_deadline_prefixes': 39,
    'p30_unexplained': 0, 'notebook_predictions_identical': 317,
    'CPU3': 'PASS', 'RTX5090_timing_measured': False,
    'Sunday_Docker_test_recommended': True,
    'Monday_test_reserved_for_final_image': True,
    'user_upload_only': True, 'portal_result': None,
    'followup': 'Await user test result; any organiser failure has first priority.',
    'protected_files_sha256': protected,
    'no_collector_or_continuation_running': True,
    'open_V24B_V26B_claims': 0,
    'current_chat_schedule': 'lifemate-v26-b-m-i-15-ph-t',
    'current_chat_active_schedule_count': 1,
}
atomic_json(S1 / 's1-user-handoff.json', record)
for filename in ['B2A.json', 'B2C.json']:
    path = BUS / filename
    with locked(path):
        bus = load(path)
        bus['updated_at'] = time
        bus['s1_user_handoff'] = record
        bus.setdefault('v26_B', {}).update(
            time=time, status='B12_COMPLETE_B20_PREPARATION',
            S1_full634_qualified=True, S1_tar_go=True, S1_user_handoff_complete=True,
            acc1_return='Returned to A after seal; see released_to_A receipt.')
        if filename == 'B2A.json':
            portal = bus['s1_portal_test']
            assert portal.get('user_report') is None and portal.get('organiser_result') is None
            portal.update(status='C_GO_USER_HANDOFF_COMPLETE_AWAITING_USER_TEST',
                          handed_to_user_at=time, C_GO_at=verdict['time'],
                          handoff_receipt=str(S1 / 's1-user-handoff.json'))
        else:
            bus['s1_tar_GO_ack'] = {
                'time': time, 'C_report': verdict['report'],
                'C_report_sha256': go['C_report_sha256'],
                'archive_sha256': go['sha256'],
                'protected_evidence_unchanged': True,
                'user_handoff_complete': True,
            }
        atomic_json(path, bus)
append_results(BUS / 'RESULTS.jsonl', [{
    'session': 'B', 'time': time, 'model': 'F5-c1646 alpha1 + WPL all5036e4',
    'checkpoint': 'F5-c1646', 'metric': 's1_tar_C_GO_user_handoff',
    'value': 'COMPLETE', 'job': None, 'archive_sha256': go['sha256'],
    'receipt': str(S1 / 's1-user-handoff.json'), 'portal_result': None,
}])
state = S1 / 'STATE.md'
history = S1 / 'state-history/STATE-before-B12-closeout-20261115.md'
with history.open('x') as handle:
    handle.write(state.read_text())
text = state.read_text()
start, end = text.index('## Current step'), text.index('## Verified archive')
text = text[:start] + '''## Current step

B11 DONE07:12. C exact-tar GO07:36; B12 user handoff complete before09:00.
Archive and all protected B11 documents remain unchanged. S1-DELIVERY.md is the
GO addendum to the preserved SUBMIT.md; s1-user-handoff.json records delivery.
The user's Sunday Docker test result is still pending, not assumed successful.
No live B collector or continuation; all16 V24B claims are terminal-collected.
Never rerun completed S1 smoke, qualification, seal or export.
First unfinished step: B20 preparation in outputs/release/v26-s2-pre/STATE.md.

''' + text[end:]
text = text.replace('C has NOT yet issued the final tar GO.',
                    'C issued final exact-tar GO at07:36:11 VN.')
start, end = text.index('## Next action'), text.index('acc1 returned explicitly')
text = text[:start] + '''## Next action

Record the user's Sunday Docker test result in B2A.s1_portal_test when received;
an organiser failure takes priority over B20. User upload/submission is pending.
Continue B20 preparation from the S1 source. D's actual frozen controller/default
config is still required at21:00; no B20 GPU proof or final source is claimed.
The user uploads to Drive and submits; B never uploads or submits.

''' + text[end:]
state.write_text(text)
lines = [
    'v26-B active; S1 per v24-B B11/B12; final image per v26-B',
    'B11 DONE07:12; C exact-tar GO07:36; B12 userhandoff DONE; Sunday test pending.',
    'Current action: B20 config/CLI/notebook preparation from S1; D freeze not present.',
    'S1 outputs/release/v24-solution1-c21-013; immutable tar14.672GiB; source2eba07d5.',
    'P50 634/634; P30 595exact+39prefix; notebook317; CPU3 PASS; no RTX5090 timing.',
    'No live collector/continuation; all16 V24B claims terminal; acc1 returned to A.',
    'S1-DELIVERY.md and s1-user-handoff.json hold GO/user delivery; SUBMIT preserved.',
    'Record user portal result in B2A.s1_portal_test; any failure is first priority.',
    'B20 Dprep20:30/freeze21:00; readerCPU13PASS74b997d2; GPUproofs pending.',
    'F4 export prepared, unlaunched; acc19 loan ended06:00; preserve live A work.',
    'B21 Mon06:00; B22 swap08:00; fallback12:00; finalselection14:00/latest14:30.',
    'No rebuildMon20:30; finaltar21:00; useruploadbefore23:00; portal23:59.',
    'Macfloor80GiB; one current-chat15minute schedule; no helpers/browser/Drive/portal.',
    'Updated: ' + time,
]
(BUS / 'B-NOW.md').write_text('\n'.join(lines) + '\n')
for filename, expected in protected.items():
    assert sha(filename) == expected, filename
with (BUS / 'v24B-B12.done').open('x') as handle:
    handle.write(json.dumps(record, indent=2) + '\n')
print(json.dumps({'status': record['status'], 'time': time,
                  'next': 'B20 preparation', 'portal_result': None}))

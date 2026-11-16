import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import append_experiment, atomic_write, now, update_state

V = Path('.codex-orchestrator/verification/T008-launch-01')
plan_path = 'research/lifemate/g1-confirmation-plan-01.json'
plan = json.loads(Path(plan_path).read_text())
state = json.loads(Path('outputs/autopilot-state.json').read_text())
pair = state['g1_pairs'][plan['pair_id']]
assert state['dev_b_uses'] == 2 and state['validation_uses'] == 0
assert pair['charged_uses'] == 1 and len(pair['members']) == 2
assert not state['running_jobs']
stamp = now()
report = {'at': stamp, 'task': 'T008', 'pair_id': plan['pair_id'], 'status': 'reserved-not-started', 'plan': plan_path, 'plan_sha256': hashlib.sha256(Path(plan_path).read_bytes()).hexdigest(), 'reservation': pair, 'budget': {'dev_b_uses': 2, 'validation_uses': 0}, 'members': {role: {'id': member['id'], 'status': 'reserved-not-started'} for role,member in plan['members'].items()}, 'g1_decision': 'PENDING both completed runs; no score claim', 'verification': str(V)}
report_path = Path('research/lifemate/g1-reservation-01.json')
assert not report_path.exists()
atomic_write(report_path, report)
journal = 'research/lifemate/experiments.jsonl'
append_experiment(journal, {'id': plan['pair_id'] + '-reservation', 'at': stamp, 'partition': 'dev-B', 'commit': plan['source_commit'], 'decision': 'reserved-before-either-run', 'reason': 'T008 G1 baseline/C1 confirmation pair authorized by v3 section7.3; exactly one use charged, preserving historical use1. No held-out inference started yet.', 'pair_id': plan['pair_id'], 'members': {r:m['id'] for r,m in plan['members'].items()}, 'heldout_uses_added': 1, 'dev_b_uses': 2, 'validation_uses': 0, 'report': str(report_path), 'plan': plan_path})
for role, member in plan['members'].items():
    append_experiment(journal, {'id': member['id'] + '-reservation', 'run_id': member['id'], 'pair_id': plan['pair_id'], 'pair_role': role, 'at': stamp, 'partition': 'dev-B', 'commit': plan['source_commit'], 'decision': 'reserved-not-started', 'reason': 'Member of the precharged G1 pair; no separate charge, no score/latency claim. Append completed aggregate under run_id after completion; never rerun a completed member.', 'fingerprint': plan['reservation_fingerprints'][role], 'samples_planned': 80, 'controller': 'baseline' if role == 'control' else 'native', 'flags': [], 'heldout_uses_added': 0, 'plan': plan_path})

def patch(s):
    assert s['dev_b_uses'] == 2 and s['validation_uses'] == 0
    s['g1_pair_reservation'].update(status='reserved', pair_id=plan['pair_id'], report=str(report_path), plan=plan_path)
    s['g1_confirmation'] = {'task': 'T008', 'pair_id': plan['pair_id'], 'plan': plan_path, 'reservation_report': str(report_path), 'status': 'reserved-not-started', 'source_frozen_through_both_members': True, 'source_snapshot': plan['source_snapshot'], 'members': report['members'], 'g1_passed': False}
    for role, member in plan['members'].items():
        assert not any(q['id'] == member['id'] for q in s['queue'])
        s['queue'].append({'id': member['id'], 'command': member['command'], 'reason': 'G1 v3 section7.3 confirmation of frozen C1 against G0 baseline on identical80 dev-B IDs; prepaid pair use2/6.', 'conditions': ['Mac model slot free; verify PID/command/start', 'Pinned source/model/data hashes and reserved command fingerprint unchanged', 'T008 launch with detach_job/launch_job and --resume', 'Control complete before candidate launch' if role == 'candidate' else 'Reservation and both member reservation events journaled'], 'status': 'reserved-not-started', 'pair_id': plan['pair_id']})
    s['next_step'] = 'T008 launch reserved G1 control detached, then WAITING. Resume T008 to verify completion and launch already-reserved C1; no new dev-B charge. Freeze all src/lifemate and pair commands until BOTH members finish; T006 integration must wait/stage externally. CLI baseline until G1 decision.'
    s['tests_passed'] = 225
    s['completed_steps'].append('T008-G1-pair-reserved-2-of-6')
    return s
update_state('outputs/autopilot-state.json', patch)

p = Path('research/lifemate/HANDOFF.md')
text = p.read_text()
lines = text.splitlines()
lines[0] = f'# HANDOFF — cập nhật {stamp}, RUNNING'
text = '\n'.join(lines) + '\n'
text = text.replace('Native rare22.8 so27.0 trên25 mẫu; G1 chưa chạy dev-B; không gọi eligibility là G1 pass.', 'Native rare22.8 so27.0 trên25 mẫu; G1 đã reserve pair2/6,chưa chạy; eligibility không phải G1 pass.')
start, end = text.index('## Job đang chạy\n'), text.index('## Bước vừa xong\n')
text = text[:start] + '''## Job đang chạy
T008 preflight xác nhận slot trống; E3n supervisor29817/worker29818 absent bằng PID+command+start.
G1 pair G1-baseline-C1-dev-B-gold-01 reserved; baseline+C1 cùng80 dev-B gold =1 use,dev-B2/6.
Plan research/lifemate/g1-confirmation-plan-01.json;reservation g1-reservation-01.json;3 reservation events journaled.
Chưa launch;control trước,candidate sau qua resumed T008;không scheduler/không chạy lại completed member.
Source13 files/model11 hashes/data/80 ordered IDs pinned;outputs/g1-source-01/lifemate là snapshot.
KHÓA src/lifemate qua CẢ HAI member vì reserved fingerprints gồm live source;T006 chỉ stage ngoài đến pair xong.
G1-preflight-gate-01.json:5 dev-A checks PASS;G1 pending;không quality claim từ tests/preflight.
225 unittest/no skips,Ruff lint+format106 files PASS;evidence .codex-orchestrator/verification/T008-launch-01/.
E3n outputs/source/logs giữ nguyên;không relaunch E3n/E2n;CLI baseline cho đến quyết định G1.
''' + text[end:]
text = text.replace('T006 tiếp theo:kiểm manifest/apply sau khi xác nhận E3n exit,full suite+Ruff+leak,commit/push;không chạy T007 vì plateau.', 'T006 tiếp theo:stage ngoài cho đến G1 pair xong;source đang khóa vì reservation;full suite+Ruff+leak trước commit/push.')
text = text.replace('T009 slot đã được giải phóng;phải kiểm script/model/data provenance hiện tại,không dùng preflight13:40 mù.', 'T009 chưa launch;T008 sở hữu slot G1 tiếp theo;phải kiểm PID/provenance hiện tại,không dùng preflight13:40 mù.')
text = text.replace('P2 freeze xong sớm;existing T008 G1 baseline+best80 dev-B pair;reserve/journal trước chạy,không dùng ở T003.', 'P2 freeze sớm;T008 G1 baseline+C1 pair đã reserve/journal,use2/6;launch control rồi candidate tuần tự,không charge thêm.')
text = text.replace('Dev-B1/6,validation0/2 không đổi;P2 cũ3,v3 mới3/10;latency1/4;consecutive discards3,plateau reached.', 'Dev-B2/6 gồm historical1+G1 pair1;validation0/2;P2 cũ3,v3 mới3/10;latency1/4;discards3,plateau frozen.')
assert len(text.splitlines()) <= 150
tmp = p.with_name('.HANDOFF.T008.tmp')
tmp.write_text(text)
os.replace(tmp, p)
print(json.dumps({'reserved': plan['pair_id'], 'dev_b_uses': 2, 'journal_events_appended': 3, 'handoff_lines': len(text.splitlines())}))

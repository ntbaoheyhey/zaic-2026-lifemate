from pathlib import Path
from autopilot_state import update_state, now
from kaggle_claims import edit_claims

stamp = now()
incoming = Path('/Users/bao/.codex/attachments/896cffbe-f33f-4a27-ab15-29d1a860a28c/Pasted text.txt').read_text()
target = Path('research/lifemate/codex-v8-R.md')
assert not target.exists() or target.read_text() == incoming
target.write_text(incoming)
mapping = {'v7-b-main-resume-01': 'R', 'v72-b-acc8-gpu-smoke-01': 'R', 'v73-a-pipeline01-s5-01': 'P', 'v7-c-asr2-flaconv-s20-03': 'P'}
with edit_claims(timeout=55) as doc:
    for row in doc['claims']:
        if row.get('job') in mapping and row.get('session') in ['A', 'B', 'C']:
            row.update(session=mapping[row['job']], previous_note=row.get('note', ''), note='chuyển sang v8', migrated_at=stamp)
            print(row['account'], row['job'], row['session'], row['status'])

def update(state):
    state.update(session='R', user_paused=False, status='running', resumed_at=stamp, resume_reason='Người dùng gửi mega prompt v8 R, yêu cầu tiếp tục.', instruction_source='research/lifemate/codex-v8-R.md', updated_at=stamp)
    state['account_policy'].update(max_accounts_per_session=4, session='R')
    state['automation'].update(status='ACTIVE', instruction_source='research/lifemate/codex-v8-R.md', verified_at=stamp)
    state['queue_v8'] = [{'id': f'R{i}', 'command': f'research/lifemate/codex-v8-R.md#R{i}', 'reason': reason, 'conditions': conditions, 'status': 'pending'} for i, reason, conditions in [(0, 'Hoàn tất main và kiểm GPU acc8', ['Không push trùng']), (1, 'Đối chiếu prompt và fast hai cấu hình', ['Train-heldout-agent độc lập train/few-shot']), (2, 'ASR context environment', ['Chỉ input environment, heldout350']), (3, 'Hậu xử lý argument', ['Mặc định tắt, ngưỡng chỉ train']), (4, 'Call đọc còn thiếu', ['Đo F1 train-heldout']), (5, 'Nghiên cứu pipeline', ['Tối đa2h, nguồn sơ cấp']), (6, 'Train vòng tiếp', ['Sau kết luận R1, dừng nhánh sau2 lần P loại'])]]
    state.setdefault('blockers', []).append({'at': stamp, 'id': 'v8-resume-inline-syntax', 'status': 'resolved', 'reason': 'Ba lần lỗi escape newline trong lệnh inline; chuyển sang lịch rồi quay lại đúng một lần bằng file Python riêng. Chưa mutation trước lỗi.'})
    return state

update_state('outputs/train-state.json', update)
path = Path('AGENTS.md')
text = path.read_text()
if not text.startswith('# LifeMate v8'):
    path.write_text('# LifeMate v8 — Phiên R (Research & Cải tiến)\n\n- Chỉ thị mới nhất ' + stamp + ': `research/lifemate/codex-v8-R.md` ghi đè xung đột bên dưới; người dùng cho tiếp tục, user_paused=false. Làm một mình tại worktree train, nhánh codex/lifemate-train.\n- R lọc trên heldout train; không chấm dev-A152 để chọn, không đổi BEST/submission. Giao ứng viên atomic qua outputs/handoff/candidates.json.\n- Đúng lịch B mỗi giờ ACTIVE theo v8 R. Pool acc1–acc8, tối đa4 account R; giữ khóa v7.2. Không model Mac/helper/subagent/browser hoặc push trùng.\n\n' + text)
print('v8 resume saved', stamp)

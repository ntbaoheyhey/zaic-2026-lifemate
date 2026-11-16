import json
import subprocess
from pathlib import Path

from autopilot_state import append_experiment, now, update_state
from kaggle_claims import edit_claims

job = 'v8-r-acc6-gpu-recheck-01'
base = Path('outputs/kaggle') / job
result = json.loads((base / 'results/account-smoke.json').read_text())
assert result['status'] == 'complete' and result['gpu_count'] == 2
assert result['gpu_names'] == ['Tesla T4', 'Tesla T4']
assert result['torch_cuda_available'] and result['torch_cuda_device_count'] == 2
assert result['internet_ok'] and result['elapsed_seconds'] <= 300
before = next(x for x in json.loads((base / 'quota-before.local.json').read_text()) if x['resource'] == 'GPU')
after = next(x for x in json.loads((base / 'quota-after.local.json').read_text()) if x['resource'] == 'GPU')
remaining = float(after['remaining'].rstrip('h'))
consumed = round(float(before['remaining'].rstrip('h')) - remaining, 2)
timestamp = now()
with edit_claims() as document:
    claim = next(c for c in document['claims'] if c.get('job') == job)
    claim.update(status='done', finished_at=timestamp, gpu_hours_actual=consumed, gpu_hours_basis='CLI quota difference rounded to0.01h', note='GPU recheck PASS: two Tesla T4, CUDA and Internet; no model; old unavailable block released.')
    for old in document['claims']:
        if old.get('account') == 'acc6' and old.get('status') == 'unavailable':
            old.update(status='released', released_at=timestamp, superseded_by=job, previous_note=old.get('note'), note='Availability restored by private GPU recheck PASS; two T4, CUDA and Internet verified.')

def record(state):
    entry = next(j for j in state['kaggle_jobs'] if j['id'] == job)
    entry.update(status='COMPLETE', completed_at=timestamp, result='PASS', result_path=str(base / 'results/account-smoke.json'), gpu_hours_actual=consumed, gpu_hours_remaining=remaining, elapsed_seconds=result['elapsed_seconds'])
    state['accounts'].setdefault('acc6', {}).update(gpu_hours_remaining=remaining, quota_checked_at=timestamp, gpu_verified=True, gpu_verified_at=timestamp, availability='ready')
    onboarding = state['account_onboarding']
    onboarding.update(status='acc6-acc7-acc8-ready', updated_at=timestamp)
    onboarding['results']['acc6']['gpu'] = dict(job=job, status='PASS', checked_at=timestamp, gpu_hours_remaining=remaining, gpu_names=result['gpu_names'], internet_ok=True, torch_cuda_available=True)
    onboarding['results']['acc6']['phone_verification'] = 'Not checked directly; GPU and Internet verified functionally by successful smoke.'
    onboarding['phone_verification'] = 'acc6, acc7 and acc8 passed functional GPU+Internet smoke; no browser verification used.'
    state['updated_at'] = timestamp
    state['last_acc6_recheck'] = dict(job=job, status='PASS', checked_at=timestamp, gpu_hours_remaining=remaining)
    return state

update_state('outputs/train-state.json', record)
head = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
append_experiment('research/lifemate/experiments-train.jsonl', dict(id=job, partition='infrastructure-no-model', commit=head, decision='GPU-recheck-PASS', reason='User-requested acc6 recheck passed: two Tesla T4, CUDA and Internet. Previous unavailable block released.', platform='kaggle', gpu='Tesla T4 x2', dtype='not-applicable', account='acc6', elapsed_seconds=result['elapsed_seconds'], gpu_hours_actual=consumed, gpu_hours_basis='CLI quota difference rounded to0.01h; includes runtime overhead.', at=timestamp))
p = Path('kaggle/ACCOUNTS.md')
text = p.read_text()
text = text.replace('| acc6 | OK | OK | ERROR / unavailable | 30.00 | Thiếu nvidia-smi dù yêu cầu T4×2; kiểm phone/GPU, chưa dùng |', '| acc6 | OK | OK | PASS T4×2 + CUDA + Internet | 29.99 | Kiểm lại04/11 15:28 PASS, đã gỡ unavailable |')
text = text.replace('acc7 đã xác minh GPU T4×2 và Internet bằng smoke private. acc6 CPU PASS nhưng GPU ERROR do thiếu nvidia-smi; metadata remote vẫn T4×2/private. Chưa xác định nguyên nhân; giữ unavailable tới khi kiểm lại đạt.', 'acc6, acc7 và acc8 đã xác minh GPU T4×2 và Internet bằng smoke private. acc6 kiểm lại v8-r-acc6-gpu-recheck-01 PASS lúc04/11 15:28: CUDA thấy2 GPU, smoke6,71s, quota29,99h. Đã gỡ unavailable; nguyên nhân lỗi runtime trước chưa xác định.')
p.write_text(text)
p = Path('research/lifemate/HANDOFF-train.md')
text = p.read_text()
text = text.replace('- acc6: người dùng yêu cầu kiểm lại; smoke private v8-r-acc6-gpu-recheck-01 đã push với T4×2/cap300s, preflight4 PASS, quota30h; giữ unavailable tới artifact GPU PASS.', '- acc6: v8-r-acc6-gpu-recheck-01 COMPLETE/PASS15:28, T4×2/CUDA/Internet, smoke6,71s/cap300; quota29,99h; claim done, đã gỡ unavailable bằng khóa chung.')
text = text.replace('- acc6 CPU PASS nhưng GPU ERROR do thiếu nvidia-smi dù yêu cầu T4×2; chưa xác định phone/GPU permission hay lỗi cấp runtime, không tự coi là dùng được.', '- acc6 lỗi GPU cũ đã được kiểm lại theo yêu cầu người dùng: artifact mới PASS; chưa xác định nguyên nhân lỗi runtime cũ, không kết luận do phone verification.')
text = text.replace('- acc6 cần kiểm phone verification/quyền GPU trước một smoke mới. Các phiên P/R không tự giả định đã mở GPU.', '- Share notebook smoke mới acc6 cho group Zalo AI Challenge 2026 quyền xem, giữ private. acc6 đã dùng được trong pool P/R.')
p.write_text(text)
print(json.dumps({'account': 'acc6', 'status': 'ready', 'gpu_hours_remaining': remaining, 'gpu_count': 2, 'internet_ok': True, 'unavailable_released': True, 'journal_rows_added': 1}))

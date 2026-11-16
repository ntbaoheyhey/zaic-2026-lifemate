"""Apply the user's explicit v28 transition once, before result inspection."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
source = Path('/Users/bao/.codex/attachments/b4aef4aa-97ee-4cb1-b5ce-a08152e6b71b/Pasted text.txt')
target = root / 'research/lifemate/codex-v28-single.md'
target.write_bytes(source.read_bytes())
md5 = hashlib.md5(target.read_bytes()).hexdigest()
bus = root / 'outputs/handoff/v22'
lanes_path = bus / 'LANES.json'
old = json.loads(lanes_path.read_text())
assert old['version'] != 'v28', 'Transition already applied; do not repeat'
snapshot = root / 'work/v27/state-before-v28'
snapshot.mkdir(exist_ok=False)
for name in ['LANES.json', 'V27-NOW.md', 'V27B-NOW.md']:
    (snapshot / name).write_bytes((bus / name).read_bytes())
owned = [f'acc{i}' for i in range(1, 22) if i != 13]
lanes = {'version': 'v28', 'lanes': {'M': {'role': 'single merged session',
    'session_claim_name': 'V27', 'job_prefixes': ['v27b-', 'v27lb-'],
    'accounts': owned, 'now_file': 'outputs/handoff/v22/V27-NOW.md',
    'learn': 'research/lifemate/v27-LEARN.md'}}, 'transfers': [], 'history_v27_9': old}
lanes_path.write_text(json.dumps(lanes, indent=2) + '\n')
p = bus / 'V27B-NOW.md'
p.write_text(f'FROZEN at {now}: merged into v28 single session; see V27-NOW.md\n' + p.read_text())
p = bus / 'V27-NOW.md'
lines = p.read_text().splitlines()
lines[0] = f'{now} v28 ACTIVE: single merged session (lanes A+B); final = c720 route; pause void'
lines.insert(1, f'Authority: research/lifemate/codex-v28-single.md MD5 {md5}; supersedes all old lane ownership, pauses, schedules and timing below. Historical NOW preserved in work/v27/state-before-v28/.')
lines.insert(2, 'V28 first stage: rescue preregistered before new results; fresh all20 account refresh, rescue launch and W2 next. LB2A/A2LB/V27B-NOW are frozen history.')
p.write_text('\n'.join(lines) + '\n')
registry = {
    'version': 'v28', 'registered_at': now, 'authority_md5': md5,
    'registered_before_new_c720_results_seen': True,
    'source_commit': 'f616445c4b17ac671406813d2f2d62c985e3b3f4',
    'selection_rule': 'First attempt counts. Rescue replaces it only after separate checker infrastructure classification; never select by output similarity.',
    'infrastructure_classes': ['model_unavailable after restart-cap exhaustion', 'Kaggle ERROR/no output', 'kernel crash', 'more than 3 hard-timeout strict call prefixes at 50 seconds'],
    'same_source_and_inputs_except_job_id': True, 'max_attempts_per_rescue': 1,
    'launch_deadline': '2026-11-16T11:30:00+07:00',
    'finish_by': '2026-11-16T14:30:00+07:00',
    'physical_gpu_hours': 6.0, 'reserve_hours': 1.0,
    'account_preference': ['acc21', 'acc18', 'acc16', 'acc2'],
    'pairs': [{'primary': f'v27b-c720-{part}-01', 'rescue': f'v27b-c720-{part}-02'}
              for part in ['p50-p0', 'p50-p1', 'notebook-p0']],
    'p30_rescues': []}
rp = root / 'work/v27/c720-rescue-registry-v28.json'
rp.write_text(json.dumps(registry, indent=2) + '\n')
print(json.dumps({'time': now, 'prompt_md5': md5, 'accounts': len(owned),
    'registry_sha256': hashlib.sha256(rp.read_bytes()).hexdigest()}))

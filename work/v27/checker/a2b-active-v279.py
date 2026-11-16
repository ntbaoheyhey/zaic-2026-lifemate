"""Independently verify active A-owned interfaces against the corrected v27.9 times."""
import hashlib
import json
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
bus = repo / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
data = load(bus / 'A2B.json')
plan = data['v27_shipping_plan']
expected = {
    'S3_seal_due': '2026-11-16T04:00:00+07:00',
    'S3_handoff_due': '2026-11-16T06:00:00+07:00',
    'S2_pre_seal_due': '2026-11-16T10:00:00+07:00',
    'S2_pre_handoff_due': '2026-11-16T11:00:00+07:00',
    'scoring_ends': '2026-11-16T17:30:00+07:00',
    'model_freeze': '2026-11-16T18:00:00+07:00',
    'tar_target_prebuilt': '2026-11-16T18:30:00+07:00',
    'tar_target_new_build': '2026-11-16T21:30:00+07:00',
    'hard_tar_deadline': '2026-11-16T22:00:00+07:00',
    'build_cutoff': '2026-11-16T22:00:00+07:00',
}
assert all(plan[key] == value for key, value in expected.items())
assert plan['version'] == 'v27.9' and plan['public_owner'] == 'B'
assert plan['public_budget_source'] == 'outputs/handoff/v22/PUBLIC-BUDGET.md'
assert (repo / plan['public_budget_source']).is_file()
assert 'public_budget_remaining' not in plan and 'fallbacks' not in plan
assert plan['hard_cutoff_fallback'] == 'Last fully sealed parity-checked C4-GO leader, otherwise S3'
assert not plan['portal_container_logs_available'] and plan['sealed_image_K5_K5b_required']
assert not plan['final_selection_written'] and data.get('final_llm') is None and data.get('final_flags') is None
receipt = load(repo / 'work/v27/a2b-active-v279-correction.json')
untouched = {k: v for k, v in data.items() if k not in {'updated_at', 'v27_shipping_plan'}}
assert hashlib.sha256(json.dumps(untouched, sort_keys=True).encode()).hexdigest() == receipt['untouched_fields_sha256']
interface = load(bus / 'A2LB.json')
assert interface['candidate_request']['deadline'] == interface['candidate_request']['latest'] == expected['model_freeze']
assert interface['candidate_request']['scoring_ends'] == expected['scoring_ends']
assert interface['delivery']['prebuilt_by'] == expected['tar_target_prebuilt']
assert interface['delivery']['new_build_by'] == expected['tar_target_new_build']
assert interface['delivery']['hard_cutoff'] == expected['hard_tar_deadline']
progress = load(bus / 'B2A.json')['s3_v279_progress']
for key in ('model_freeze', 'tar_target_prebuilt', 'tar_target_new_build', 'hard_tar_deadline', 'build_cutoff'):
    assert progress[key] == expected[key]
schedule_path = Path.home() / '.codex/automations/lifemate-v27-m-t-phi-n-m-i-15-ph-t-2/automation.toml'
schedule = tomllib.loads(schedule_path.read_text())
assert schedule['status'] == 'ACTIVE' and schedule['rrule'] == 'FREQ=MINUTELY;INTERVAL=15'
assert schedule['target_thread_id'] == '01a1dfb8-d4c7-7f11-8dfb-151eb12f7e5c'
assert '18:00 VN is the MODEL freeze' in schedule['prompt']
active = [tomllib.loads(p.read_text()) for p in schedule_path.parents[1].glob('lifemate*/automation.toml')]
assert [s['id'] for s in active if s.get('status') == 'ACTIVE' and s.get('target_thread_id') == schedule['target_thread_id']] == [schedule['id']]
prompt = repo / 'research/lifemate/codex-v27-single.md'
assert hashlib.md5(prompt.read_bytes()).hexdigest() == 'd39bdb954c184ad13b90953651b429c0'
target = bus / 'C/v27C-A2B-active-v279.json'
assert not target.exists()
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'Active A2B/A2LB/B2A timeline and ownership only; no model selection or image approval.',
          'times': expected, 'public_owner': 'B', 'one_active_A_heartbeat': True,
          'nonplan_A2B_fields_unchanged': True, 'final_llm_selected': False,
          'prompt_md5': hashlib.md5(prompt.read_bytes()).hexdigest(),
          'evidence': {str(p.relative_to(repo)): sha(p) for p in (bus / 'A2B.json', bus / 'A2LB.json', bus / 'B2A.json')},
          'separate_checker': True, 'script_sha256': sha(Path(__file__)), 'ship_approved': False}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({key: report[key] for key in ('verdict', 'scope', 'final_llm_selected', 'ship_approved')}))

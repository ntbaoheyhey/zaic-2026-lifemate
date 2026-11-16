"""Move the failed-before-fit F5 attempt to a verified idle A account."""
import base64
import copy
import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from v22_jobs import seal
from v22_training import sha

load = lambda p: json.loads(Path(p).read_text())
bus = Path('outputs/handoff/v22')
manifest = load(bus / 'A7-friday-inputs.json')
record = manifest['arms']['F5']
parent = record['job']
assert parent == 'v22a-f5-fri-seg01'
claims = load('outputs/handoff/kaggle-claims.json')['claims']
old_claim = next(c for c in claims if c['job'] == parent)
assert old_claim['session'] == 'V22A' and old_claim['status'] == 'failed'
collected = Path('outputs/kaggle') / parent / 'collected'
receipt = load(collected / 'collection.json')
assert receipt['remote_status'] == 'ERROR'
assert receipt['gpu_hours_actual'] == 0
assert not (collected / 'fit/latest.json').exists()
assert 'Temporary failure in name resolution' in (collected / 'install.log').read_text()
account = 'acc11'
assert account not in manifest['B_reserved']
assert not any(c['account'] == account and c['status'] in {'running', 'claimed', 'reserved', 'unavailable'} for c in claims)
mapping = load('kaggle/accounts.local.json')
folder = Path(mapping[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi()
api.authenticate()
quota = api.quota_view().gpu_quota
remaining = (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600
stamp = datetime.now().astimezone()
deadline = datetime.fromisoformat(manifest['finish_before'])
cap = math.floor(min(11, remaining - .7, (deadline - stamp).total_seconds() / 3600 - .1) * 3600)
assert remaining >= 3 and cap > 0 and quota.time_reserved.total_seconds() == 0
old = Path('kaggle/jobs') / parent
plan = load(old / 'plan.local.json')
original = copy.deepcopy(plan)
job = 'v22a-f5-fri-seg01-r02'
output = Path('kaggle/jobs') / job
assert not output.exists() and not any(c['job'] == job for c in claims)
plan['job'] = job
plan['config']['job'] = job
plan['hard_wall_seconds'] = cap
plan['config']['arm']['time_cap_hours'] = 22 + cap / 3600
plan['friday_extra'].update(extra_segment_hours=cap / 3600, same_account=account)
plan['retry'] = {
    'attempt': 2, 'failed_job': parent,
    'diagnosis': 'acc13 CPU runtime and PyPI DNS startup failure; zero training and zero GPU charge',
    'fix': 'User excluded acc13; move unchanged recipe to previously GPU-verified idle acc11',
    'user_instruction': 'Skip acc13', 'failed_gpu_hours': 0,
}
expected_config = copy.deepcopy(original['config'])
expected_config['job'] = job
expected_config['arm']['time_cap_hours'] = 22 + cap / 3600
assert plan['config'] == expected_config
assert plan['files'] == original['files'] and plan['pins'] == original['pins']
pre = seal(plan, base64.b64decode(plan['files']['scripts/v22_worker.py']), output)
cpu = load(old / 'cpu-preflight.json')
cpu.update(pre, passed=True, retry=plan['retry'], live_quota={'time':stamp.isoformat(), 'remaining_hours':remaining}, same_recipe_and_pools=True)
(output / 'cpu-preflight.json').write_text(json.dumps(cpu, indent=2) + '\n')
record.setdefault('failed_attempts', []).append({'job':parent, 'account':'acc13', 'status':'FAILED_BEFORE_TRAINING', 'gpu_hours_actual':0, 'collection':str(collected / 'collection.json')})
record.update(job=job, account=account, status='LOCAL_FRIDAY_PREPARED', attempt=2,
              preflight=str(output / 'cpu-preflight.json'), control_sha256=sha(output / 'plan.local.json'),
              friday_extra=plan['friday_extra'], retry=plan['retry'], next_action='Upload control and grant sources, then push after fresh inventory/quota under the claim lock')
for name in ('submitted_at', 'expected_end', 'collection', 'kernel_sources'):
    record.pop(name, None)
manifest['excluded_accounts'] = sorted(set(manifest.get('excluded_accounts', [])) | {'acc13'})
manifest['updated_at'] = stamp.isoformat()
(bus / 'A7-friday-inputs.json').write_text(json.dumps(manifest, indent=2) + '\n')
fresh = load(bus / 'A7-inputs.json')
fresh['arms']['F5'].update(account=account, status='FRIDAY_REPLACEMENT_PREPARED_EXACT_RESUME_REQUIRED')
fresh['excluded_accounts'] = sorted(set(fresh.get('excluded_accounts', [])) | {'acc13'})
(bus / 'A7-inputs.json').write_text(json.dumps(fresh, indent=2) + '\n')
handoff = load(bus / 'A2B.json')
handoff['account_exclusions'] = {'acc13': {'time':stamp.isoformat(), 'reason':'Explicit user instruction: skip acc13', 'replacement_for_F5':'acc11'}}
handoff['v22_3']['F5_account'] = account
handoff['v22_2']['Saturday_order'] = [{'mode':'exact_resume_same_accounts','arms':['F4','D4','F3','D3','F5','F4s']}, {'mode':'fresh_wave1','arms':['D1','D2','D5','D4i']}]
handoff['v22_2']['fresh_arms_ready'] = [r for r in handoff['v22_2']['fresh_arms_ready'] if r['arm'] not in {'F5','F4s'}]
handoff['v22_2']['account_plan_note'] = 'User excluded acc13; F5 Friday replacement and Saturday exact continuation use acc11. Preserve B reservations and two eval accounts; recheck live inventory/quota at every push.'
(bus / 'A2B.json').write_text(json.dumps(handoff, indent=2) + '\n')
print(json.dumps({'arm':'F5','account':account,'job':job,'cap_hours':cap/3600,'remaining_hours':remaining,'gpu_jobs_launched':0,'attempt':2}))

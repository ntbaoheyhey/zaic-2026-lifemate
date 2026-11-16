"""Collect only the newly authorized no-data CUDA probes."""
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, '.worktrees/ship/scripts')
from kaggle_claims import edit_claims

mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
rows = []
for account in ('acc18','acc19','acc20'):
    jobid = f'v22b-{account}-gpu-smoke-01'
    claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
    claim = next((c for c in claims if c['job'] == jobid), None)
    if claim is None:
        rows.append({'account': account, 'job': jobid, 'status': 'NOT_SUBMITTED'})
        continue
    saved = Path('outputs/kaggle') / jobid / 'collected/collection.json'
    if claim['status'] == 'done' and saved.exists():
        row = json.loads(saved.read_text())
        rows.append(row)
        print(json.dumps(row), flush=True)
        continue
    folder = Path(mapping[account]).expanduser()
    os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
    os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    now = datetime.datetime.now().astimezone().isoformat()
    row = {'account': account, 'job': jobid, 'time': now, 'status': status}
    if status == 'COMPLETE':
        sharing = json.loads((Path('outputs/handoff/v22') / (jobid + '-launch') / 'sharing-kernels.json').read_text())
        assert sharing['private_after']
        out = Path('outputs/kaggle') / jobid / 'collected'
        out.mkdir(exist_ok=True)
        result_path = out / 'account-smoke.json'
        if not result_path.exists():
            files, page = api.kernels_output(claim['kernel_slug'] + '/1', str(out), file_pattern='^account-smoke.json$', force=False, quiet=True)
            assert not page
        result = json.loads(result_path.read_text())
        passed = result['status'] == 'complete' and result['cuda_operation_ok'] and result['internet_ok'] and result['gpu_count'] == 2 and all('T4' in n for n in result['gpu_names'])
        assert passed
        quota = api.quota_view().gpu_quota
        remaining = (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600
        actual = claim['quota_at_claim'] - remaining
        assert actual >= 0
        row.update(gpu_runtime_verified=True, gpu_count=result['gpu_count'], gpu_names=result['gpu_names'], gpu_hours_actual=actual, gpu_hours_remaining=remaining, cap_hours=.1, cap_pass=actual <= .1, private_group_editor_verified=sharing['verified'], smoke_sha256=hashlib.sha256(result_path.read_bytes()).hexdigest())
        receipt = out / 'collection.json'
        if not receipt.exists():
            receipt.write_text(json.dumps(row, indent=2) + '\n')
        with edit_claims(handoff='outputs/handoff/v22/B-NOW.md') as document:
            c = next(c for c in document['claims'] if c['job'] == jobid)
            c.update(status='done', last_verified_at=now, last_remote_status=status, collected_at=now, gpu_hours_actual=actual, quota_remaining_after=remaining, gpu_hours_actual_note='Exclusive-account quota delta for a private no-model/no-data CUDA probe.', note='CUDA T4x2, tensor operation and Internet PASS; private; group Editor verified=' + str(sharing['verified']))
    rows.append(row)
    print(json.dumps(row), flush=True)
Path('work/v22b/account-probe-status.json').write_text(json.dumps(rows, indent=2) + '\n')

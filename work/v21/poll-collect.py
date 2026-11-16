"""Collect retained v21 light evidence without model or optimizer tensors."""
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from kaggle_claims import edit_claims

mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
snapshot = []
for job in sys.argv[1:]:
    claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
    claim = next(c for c in claims if c['job'] == job)
    collected = Path('outputs/kaggle') / job / 'collected'
    receipt = collected / 'collection.json'
    if receipt.exists():
        print(json.dumps({'job': job, 'state': 'ALREADY_COLLECTED'}), flush=True)
        continue
    due=claim.get('next_status_after')
    if due and datetime.datetime.now().astimezone() < datetime.datetime.fromisoformat(due):
        print(json.dumps({'job':job,'status':'WAIT_UNTIL_DUE','next_status_after':due}),flush=True)
        continue
    folder = Path(mapping[claim['account']]).expanduser()
    os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
    os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    now = datetime.datetime.now().astimezone().isoformat()
    row = {'job': job, 'account': claim['account'], 'time': now, 'remote_status': status}
    if status in ('COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'):
        collected.mkdir(parents=True, exist_ok=True)
        # No tensors, optimizer, model, embedded input plan or sample attempt payload.
        pattern = (
            r'^probe/((h20|asr20)([.]traces|[.]run)?[.]jsonl?|report[.]json|startup[.]jsonl|trial-[1-4]([.]traces|[.]run)?[.]jsonl?|pairs[.]jsonl|(teacher-forced|train100|train45|h50|merged|unmerged)(-startup|[.]traces|[.]run)?[.]jsonl?)$'
            r'|^(probe|training)[.]log$'
            r'|^(startup|await-local-guard)[.]json$'
            r'|^(release|model-spec)[.]json$'
            r'|^fit/(resume-receipt[.]json|loss-guard[.]jsonl)$'
            r'|^(input-provenance|wall-result|fit-curve|continuation-required|epoch-001-spec|g1-spec)[.]json$'
            r'|^(H150|A152|A152-gold|public)([.](traces|run))?[.]jsonl?$'
            r'|^(H150|A152|A152-gold|public|training-[0-9]+|install)[.]log$'
            r'|^fit/(training[.]json|steps[.]jsonl|epoch-[0-9]+/progress[.]json)$'
            r'|^epoch-[0-9]+/(fit/(training[.]json|steps[.]jsonl)|training-[0-9]+[.]log|evaluation[.]log)$'
            r'|^epoch-[0-9]+/evaluation/(teacher-forced|train100|h50)([.](traces|run))?[.]jsonl?$'
        )
        re.compile(pattern)
        files, cursor = api.kernels_output(claim['kernel_slug'] + '/1', str(collected),
            file_pattern=pattern, quiet=True, force=False, page_size=100)
        if cursor:
            raise RuntimeError('Incomplete paginated collection')
        quota = api.quota_view().gpu_quota
        remaining = (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600
        actual = claim['quota_at_claim'] - remaining
        if actual < 0 or quota.time_reserved.total_seconds() != 0:
            raise RuntimeError('Quota delta requires an exclusive terminal account')
        row.update(gpu_hours_actual=actual, cap_hours=claim['gpu_hours_estimate'],
            cap_pass=actual <= claim['gpu_hours_estimate'], quota_remaining_after=remaining,
            files_sha256={str(Path(p).relative_to(collected)): hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in files},
            intermediate_weights_downloaded=False)
        receipt.write_text(json.dumps(row, indent=2) + '\n')
        with edit_claims(handoff='research/lifemate/V21-NOW.md') as document:
            entry = next(c for c in document['claims'] if c['job'] == job)
            entry.update(status='done', last_remote_status=status, last_verified_at=now,
                collected_at=now, gpu_hours_actual=actual, quota_remaining_after=remaining,
                note='v21 light evidence collected; score locally before any continuation or promotion.')
        row = {k: v for k, v in row.items() if k != 'files_sha256'} | {'file_count': len(files)}
    if status not in ('COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'):
        with edit_claims(handoff='research/lifemate/V21-NOW.md') as document:
            entry=next(c for c in document['claims'] if c['job']==job)
            entry.update(last_verified_at=now,last_remote_status=status,next_status_after=(datetime.datetime.fromisoformat(now)+datetime.timedelta(minutes=15)).isoformat())
    snapshot.append(row)
    print(json.dumps(row), flush=True)
Path('work/v21/status-'+datetime.datetime.now().strftime('%H%M%S')+'.json').write_text(json.dumps(snapshot, indent=2) + '\n')

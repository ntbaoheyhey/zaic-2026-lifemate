"""Save a fresh complete inventory without replacing earlier audit evidence."""
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / n) for n in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1', 'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from share_records import metadata
from lifemate.run_io import atomic_json

dest = root / 'work/v27/idle-inventory-v278-2152'
assert not dest.exists()
dest.mkdir()
claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
summary = []
for account in ('acc17', 'acc1', 'acc8', 'acc9', 'acc21'):
    api = authenticate(root, account)
    rows, seen, page, unidentified = [], set(), 1, []
    while True:
        kernels = api.kernels_list(mine=True, page=page, page_size=100, sort_by='dateRun')
        for kernel in kernels:
            ref = kernel.ref
            if not ref:
                unidentified.append(json.loads(kernel.to_json()))
                continue
            assert ref not in seen
            seen.add(ref)
            try:
                status = str(api.kernels_status(ref).status).split('.')[-1]
            except Exception as error:
                if getattr(getattr(error, 'response', None), 'status_code', None) != 404:
                    raise
                status = 'NO_SAVED_SESSION_404'
            row = {'ref': ref, 'status': status}
            matches = [c for c in claims if c.get('account') == account and c.get('kernel_slug') == ref]
            row['claims'] = [{k: c.get(k) for k in ('job', 'status', 'last_remote_status', 'notebook_version')} for c in matches]
            if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
                with api.build_kaggle_client() as client:
                    detail = metadata(client, {'kind': 'kernels', 'ref': ref})
                row.update({k: detail.get(k) for k in ('enableGpu', 'currentVersionNumber', 'lastRunTime')})
            rows.append(row)
        if len(kernels) < 100:
            break
        page += 1
    quota = api.quota_view().gpu_quota
    active = [r for r in rows if r['status'] in {'RUNNING', 'QUEUED'}]
    record = {'time': datetime.now().astimezone().isoformat(), 'account': account,
              'pages': page, 'unidentified': unidentified, 'quota': quota.to_dict(),
              'rows': rows, 'active': active, 'read_only': True}
    atomic_json(dest / (account + '.json'), record)
    brief = {'account': account, 'time': record['time'], 'pages': page,
             'total': len(rows), 'unidentified': len(unidentified),
             'active': [{**r, 'ref': r['ref'].split('/')[-1]} for r in active]}
    summary.append(brief)
    print(json.dumps(brief), flush=True)
atomic_json(dest / 'summary.json', summary)

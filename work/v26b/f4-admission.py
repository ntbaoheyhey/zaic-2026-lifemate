"""Read complete owned-account inventory and pinned export dependencies."""
import json
from datetime import datetime, timedelta
from pathlib import Path

from kaggle_common import authenticate, load, metadata, now
from kaggle_claims import eligible_accounts, inventory_jobs

ACCOUNT = 'acc19'
PREP = Path('work/v26b/f4-weights-preparation')


def inventory(api):
    kernels, tokens, token, pages = {}, set(), None, 0
    while True:
        response = api.kernels_list_with_response(
            mine=True, page_size=100, sort_by='dateRun', page_token=token)
        pages += 1
        for kernel in response.kernels or []:
            if kernel and kernel.ref:
                assert kernel.ref not in kernels, 'Repeated kernel across inventory pages'
                kernels[kernel.ref] = kernel
        token = response.next_page_token
        if not token:
            break
        assert token not in tokens, 'Repeated inventory cursor'
        tokens.add(token)
    rows, active = [], []
    for ref in kernels:
        try:
            status = str(api.kernels_status(ref).status).split('.')[-1]
        except Exception as error:
            if getattr(getattr(error, 'response', None), 'status_code', None) != 404:
                raise
            status = 'NO_SAVED_SESSION_404'
        row = {'ref': ref, 'status': status}
        if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
            with api.build_kaggle_client() as client:
                meta = metadata(client, {'kind': 'kernels', 'ref': ref})
            if status == 'NO_SAVED_SESSION_404' and meta.get('currentVersionNumber') is None:
                timestamp = datetime.fromisoformat(meta['lastRunTime'].replace('Z', '+00:00'))
                assert timestamp < now() - timedelta(days=1), 'Preserve recent unsaved session'
                row['preserved_unsaved'] = True
            elif status in {'RUNNING', 'QUEUED'}:
                active.append(ref)
            else:
                raise RuntimeError('Preserve unresolved live account session: ' + status)
        rows.append(row)
    quota = api.quota_view().gpu_quota
    remaining = (quota.total_time_allowed - quota.time_used).total_seconds() / 3600
    return {'time': now().isoformat(), 'account': ACCOUNT, 'pages': pages,
            'complete': True, 'kernels': rows, 'active_refs': active,
            'remaining_hours': remaining, 'quota': quota.to_dict()}


def admission(document, observed):
    active = inventory_jobs(document, ACCOUNT, observed['active_refs'],
                            sessions={'V24B', 'V26B'})
    evidence = {ACCOUNT: {
        'inventory_idle': not active, 'inventory_verified': True,
        'inventory_active_jobs': active, 'gpu_verified': True,
        'gpu_hours_remaining': observed['remaining_hours'],
    }}
    assert ACCOUNT in eligible_accounts(document, 'V26B', {ACCOUNT: 1.0}, evidence)
    return active


if __name__ == '__main__':
    assert Path('outputs/handoff/v22/v24B-B12.done').exists()
    loan = next(x for x in load('outputs/handoff/v22/B2A.json')['released_to_A']
                if x.get('account') == ACCOUNT)
    assert datetime.fromisoformat(loan['available_until']) < now()
    api, _ = authenticate(ACCOUNT)
    prep = load(PREP / 'preflight.json')
    dependencies = []
    with api.build_kaggle_client() as client:
        for kind, refs in [('datasets', prep['datasets']), ('kernels', prep['kernel_sources'])]:
            for ref in refs:
                value = metadata(client, {'kind': kind, 'ref': ref})
                assert value['isPrivate']
                dependencies.append({'kind': kind, 'ref': ref, 'readable_private': True,
                                     'metadata': value})
    observed = inventory(api)
    active = admission(load('outputs/handoff/kaggle-claims.json'), observed)
    record = {'status': 'OWNED_SLOT_ADMISSIBLE', **observed,
              'dependencies': dependencies, 'active_jobs': active,
              'loan_window_ended': loan['available_until'], 'new_cap_hours': 1.0,
              'margin_hours': 1.0, 'launch_called': False}
    destination = PREP / 'admission-precheck.json'
    with destination.open('x') as handle:
        handle.write(json.dumps(record, indent=2) + '\n')
    print(json.dumps({k: record[k] for k in ['status', 'time', 'account', 'pages',
                                          'remaining_hours', 'active_jobs']}))

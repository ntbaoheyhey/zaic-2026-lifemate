"""Read the released slot before the conditional queue relocation; no mutations."""

from pathlib import Path

from kaggle_common import (
    atomic_json,
    authenticate,
    metadata,
    now,
    parity_loan,
    validate_parity_loan,
)

ROOT = Path('outputs/release/v24-solution1-c21-013')
loan = parity_loan('acc1')
api, _ = authenticate('acc1')
validate_parity_loan(loan, 'v24b-s1-c21-013-paired-p1-03', 14400, now())
quota = api.quota_view().gpu_quota
remaining = (quota.total_time_allowed - quota.time_used).total_seconds() / 3600
assert remaining >= 5
inventory, active = [], []
for kernel in api.kernels_list(mine=True, page_size=100, sort_by='dateRun'):
    if not kernel.ref:
        continue
    try:
        status = str(api.kernels_status(kernel.ref).status).split('.')[-1]
    except Exception as error:
        if getattr(getattr(error, 'response', None), 'status_code', None) != 404:
            raise
        status = 'NO_SAVED_SESSION_404'
    if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
        with api.build_kaggle_client() as client:
            entry = metadata(client, {'kind': 'kernels', 'ref': kernel.ref})
        if not (status == 'NO_SAVED_SESSION_404' and entry.get('currentVersionNumber') is None):
            active.append(kernel.ref)
    inventory.append({'ref': kernel.ref, 'status': status})

record = {
    'time': now().isoformat(),
    'status': 'IDLE_QUOTA_SUFFICIENT' if not active else 'BUSY_PRESERVE',
    'account': 'acc1',
    'loan_release_time': loan['released_at'],
    'available_until': loan['available_until'],
    'remaining_hours': remaining,
    'new_job_hours': 4,
    'margin_hours': 1,
    'active_kernels': active,
    'inventory': inventory,
    'cancel_called': False,
    'new_gpu_launches': False,
}
atomic_json(ROOT / 'attempt3-loan-precheck.json', record)
print({key: value for key, value in record.items() if key != 'inventory'}, flush=True)

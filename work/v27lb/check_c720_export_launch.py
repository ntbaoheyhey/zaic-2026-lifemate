"""Check raw first c720 export admission and publish only observed launch status."""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
BUS = ROOT / 'outputs/handoff/v22'
JOB = 'v27lb-g1d-c720-merge-01'
WORK = Path(__file__).parent / 'exports' / JOB
TARGET = BUS / 'C' / f'v27C-{JOB}-launch-actual.json'


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert not TARGET.exists(), 'Preserve the completed launch audit'
    pre = load(WORK / 'preflight.json')
    check = load(BUS / 'C' / f'v27C-{JOB}-plan.json')
    assert pre['job'] == check['job'] == JOB and check['verdict'] == 'GO'
    for name, key in [('notebook.ipynb', 'notebook_sha256'), ('plan.local.json', 'plan_sha256'),
                      ('source/release.json', 'source_release_sha256'), ('preflight.json', 'preflight_sha256')]:
        assert sha(WORK / name) == check[key]
    lanes = load(BUS / 'LANES.json')
    assert pre['account'] == 'acc21' and 'acc21' in lanes['lanes']['B']['accounts']
    assert not any(t['account'] == 'acc21' and t['from'] == 'B' for t in lanes['transfers'])
    inventory = load(WORK / 'launch/inventory.json')
    assert inventory['gpu_verified'] and inventory['kernels']
    assert inventory['gpu_batch_concurrent'] == 2
    assert inventory['inventory_gpu_jobs'] == [] and inventory['inventory_idle'] is True
    assert pre['physical_gpu_hour_cap'] == 2 and pre['wall_cap_hours'] == 1
    assert inventory['gpu_hours_remaining'] >= 3
    claimed = load(WORK / 'launch/claim.json')
    current = next(c for c in load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == JOB)
    assert all(current[k] == claimed[k] for k in ('job', 'account', 'session', 'kernel_slug', 'claimed_at'))
    assert current['session'] == 'V27LB' and current['account'] == 'acc21'
    assert current['notebook_version'] == 1 and current['gpu_hours_estimate'] == 2
    assert datetime.fromisoformat(claimed['claimed_at']) + timedelta(hours=1) <= datetime.fromisoformat(claimed['finish_by'])
    push = load(WORK / 'launch/push-result.json')
    assert push['versionNumber'] == 1 and push['ref'].removeprefix('/code/') == current['kernel_slug']
    assert not any(push.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    privacy = load(WORK / 'launch/privacy.json')
    assert privacy['private'] and privacy['group_editor_verified']
    launched = load(WORK / 'launched.json')
    assert launched['job'] == JOB and launched['account'] == 'acc21'
    assert launched['private_group_shared'] and launched['weights_downloaded'] is False
    assert launched['status'] in {'QUEUED', 'RUNNING', 'COMPLETE'}
    leader = load(BUS / 'LB2A.json')
    assert leader['candidate_job'] == pre['public_job'] and leader['public_score'] == 58.33
    assert leader['sha256'] == pre['public_sha256'] and leader['export_job'] == JOB
    stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
    report = {'time': stamp, 'verdict': 'GO', 'job': JOB, 'account': 'acc21',
              'inventory_entries': len(inventory['kernels']), 'quota_h': inventory['gpu_hours_remaining'],
              'physical_cap_h': 2, 'reserve_h': 1, 'inventory_idle': True,
              'notebook_version': 1, 'status_at_launch': launched['status'],
              'submitted_at': current['submitted_at'], 'source_sha256': sha(Path(__file__)),
              'pins': {name: sha(WORK / name) for name in ('launch/inventory.json', 'launch/claim.json',
                       'launch/push-result.json', 'launch/privacy.json', 'launched.json', 'preflight.json')},
              'scope': 'Actual first launch, ownership, full inventory, quota and private sharing only.',
              'GPU_model_result_GO': False, 'weights_downloaded': False}
    TARGET.write_text(json.dumps(report, indent=2) + '\n')
    leader.setdefault('proposed_at', leader['time'])
    leader.update(time=stamp, export_status=launched['status'], export_account='acc21',
                  export_kernel=current['kernel_slug'], export_submitted_at=current['submitted_at'],
                  export_launch_receipt=str(TARGET.relative_to(ROOT)), export_launch_receipt_sha256=sha(TARGET))
    temporary = BUS / 'LB2A.json.tmp'
    temporary.write_text(json.dumps(leader, indent=2) + '\n')
    temporary.replace(BUS / 'LB2A.json')
    print(json.dumps({k: report[k] for k in ('verdict', 'job', 'quota_h', 'inventory_entries', 'status_at_launch', 'submitted_at')}))


if __name__ == '__main__':
    main()

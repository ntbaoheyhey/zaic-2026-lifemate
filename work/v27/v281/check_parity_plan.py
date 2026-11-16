"""Independently decode an actual qualification notebook and its registered plan."""
import json
import sys
from common import ROOT, load, sha, write, now
from parity_contract import (registered, account_allowed, decode, locations,
    source_check_path, plan_check_path, notebook, caps, FINISH)


def check(key, name):
    row = registered(key, name)
    work, dest = locations(key, name)
    receipt = load(dest / 'receipt.json')
    account_allowed(receipt['account'])
    source_review = load(source_check_path(key))
    assert source_review['verdict'] == 'GO' and source_review['separate_checker']
    assert sha(work / 'source/release.json') == source_review['source_release_sha256']
    assert sha(work / 'payload.json') == source_review['payload_sha256']
    expected = load(work / (name + '.template.json'))
    wall, physical = caps(row['mode'], row['shard'])
    expected.update(hard_wall_seconds=wall, physical_gpu_hour_cap=physical)
    nb = load(dest / 'notebook.ipynb')
    payload, plan = decode(nb)
    assert plan == load(dest / 'plan.json') == expected
    assert payload == load(work / 'payload.json')
    assert nb == notebook(payload, plan), 'Supervisor must be the unchanged proven generator'
    assert (plan['job'], plan['mode'], plan['shard'], plan['seconds']) == (name, row['mode'], row['shard'], row['seconds'])
    assert not plan['training'] and not plan['preparation_only']
    assert plan['D_controller_freeze_required'] and plan['authorization'] == 'USER-APPROVED v26-B'
    assert plan['policy'] == 'v26-B' and plan['v27_authorization'] == 'USER-APPROVED v28.1 W4b'
    assert plan['qualified_release_sha256'] == source_review['source_release_sha256']
    assert plan['reused_model_release_sha256'] == source_review['export_release_sha256']
    assert receipt['job'] == name and receipt['candidate'] == key
    assert receipt['finish_by'] == FINISH and receipt['wall_cap_hours'] == wall / 3600
    assert receipt['physical_gpu_hour_cap'] == physical
    assert receipt['source_checker_sha256'] == sha(source_check_path(key))
    assert receipt['source_release_sha256'] == source_review['source_release_sha256']
    assert receipt['plan_sha256'] == sha(dest / 'plan.json')
    assert receipt['notebook_sha256'] == sha(dest / 'notebook.ipynb')
    result = {'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
        'job': name, 'account': receipt['account'], 'source_release_sha256': source_review['source_release_sha256'],
        'source_checker_sha256': sha(source_check_path(key)), 'plan_sha256': sha(dest / 'plan.json'),
        'notebook_sha256': sha(dest / 'notebook.ipynb'), 'receipt_sha256': sha(dest / 'receipt.json'),
        'scope': 'Actual immutable notebook and plan only; access and fresh admission still required',
        'producer_metrics_read': False, 'parity_result_approved': False}
    write(plan_check_path(name), result)
    print(json.dumps({'job': name, 'verdict': 'GO', 'scope': result['scope']}))


if __name__ == '__main__':
    check(*sys.argv[1:])

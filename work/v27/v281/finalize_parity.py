"""Assign a checked source template to one account; no GPU or remote mutation."""
import copy
import json
import sys
from common import ROOT, HERE, load, sha, write, now
from parity_contract import (registered, account_allowed, locations, source_check_path,
                             notebook, caps, FINISH)


def prepare(key, name, account):
    row = registered(key, name)
    account_allowed(account)
    work, dest = locations(key, name)
    assert not dest.exists(), 'Preserve earlier account preparation'
    review = load(source_check_path(key))
    assert review['verdict'] == 'GO' and review['separate_checker']
    assert sha(work / 'source-receipt.json') == review['source_receipt_sha256']
    assert sha(work / 'source/release.json') == review['source_release_sha256']
    assert sha(work / 'payload.json') == review['payload_sha256']
    expected = next(r for r in review['jobs'] if r['job'] == name)
    assert sha(work / (name + '.template.json')) == expected['template_sha256']
    plan = copy.deepcopy(load(work / (name + '.template.json')))
    wall, physical = caps(row['mode'], row['shard'])
    plan.update(hard_wall_seconds=wall, physical_gpu_hour_cap=physical)
    write(dest / 'plan.json', plan)
    write(dest / 'notebook.ipynb', notebook(load(work / 'payload.json'), plan))
    write(dest / 'receipt.json', {'time': now().isoformat(), 'status': 'PREPARED_AWAIT_CHECKER',
        'job': name, 'candidate': key, 'account': account, 'mode': row['mode'], 'shard': row['shard'],
        'plan_sha256': sha(dest / 'plan.json'), 'notebook_sha256': sha(dest / 'notebook.ipynb'),
        'source_release_sha256': review['source_release_sha256'],
        'source_checker_sha256': sha(source_check_path(key)), 'wall_cap_hours': wall / 3600,
        'physical_gpu_hour_cap': physical, 'finish_by': FINISH, 'GPU_started': False})
    print(json.dumps({'job': name, 'account': account, 'status': 'PREPARED_AWAIT_CHECKER'}))


if __name__ == '__main__':
    prepare(*sys.argv[1:])

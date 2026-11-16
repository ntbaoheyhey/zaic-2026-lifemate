"""Diagnose and grant only requested viewers on the B-owned c720 version1 output."""
import argparse
import copy
import json

import c720_lane_a_access as access
from kagglesdk.security.types.iam_service import (
    GetIamPolicyRequest,
    SetIamPolicyRequest,
)
from repair_export_access import identify
from share_records import metadata, principals
from v25_collect import authenticate

from lifemate.run_io import atomic_json

OUT = access.OUT / 'scoped-repair'


def bindings_for(before, targets):
    ids = [t['user_id'] for t in targets]
    access.require(len(ids) == len(set(ids)) and all(ids), 'Duplicate/empty recipient')
    existing = {m['user']['id'] for b in before.get('bindings', [])
                for m in b.get('members', []) if 'user' in m}
    access.require(not existing.intersection(ids), 'Existing explicit recipient cannot read; diagnose')
    bindings = copy.deepcopy(before.get('bindings', []))
    if ids:
        viewer = next((b for b in bindings if b['role'] == 'CANONICAL_ROLE_VIEWER'), None)
        if viewer is None:
            viewer = {'role': 'CANONICAL_ROLE_VIEWER', 'members': []}
            bindings.append(viewer)
        viewer.setdefault('members', []).extend({'user': {'id': value}} for value in ids)
    return bindings


def plan():
    request, _, _ = access.gates()
    access.require(not OUT.exists(), 'Preserve prior diagnosis')
    OUT.mkdir()
    kernel = request['kernel']
    api = authenticate(access.ROOT, 'acc21')
    with api.build_kaggle_client() as client:
        owner = identify(client)
        access.require(owner.username == kernel.split('/')[0], 'Wrong owner authentication')
        meta = metadata(client, {'kind': 'kernels', 'ref': kernel})
        access.check_metadata(meta, meta['id'])
        resource = {'type': 'KAGGLE_RESOURCE_TYPE_KERNELS', 'id': meta['id']}
        before = client.security.iam_client.get_iam_policy(
            GetIamPolicyRequest.from_dict({'resourceId': resource})).to_dict()
    access.check_policy(before, owner.username)
    missing, rows = [], []
    for account in access.ACCOUNTS:
        if (access.OUT / account / access.MANIFEST).exists():
            access.require(access.sha(access.OUT / account / access.MANIFEST)
                           == access.load(access.EXPORT)['release_sha256'], 'Existing successful read changed')
            rows.append({'account': account, 'read': 'EXISTING_EXACT_MANIFEST'})
            continue
        api = authenticate(access.ROOT, account)
        stage = 'metadata'
        with api.build_kaggle_client() as client:
            target = identify(client)
            row = {'account': account, 'user_id': target.user_id}
            try:
                actual = metadata(client, {'kind': 'kernels', 'ref': kernel})
                access.check_metadata(actual, meta['id'])
                stage = 'version1_session_listing'
                names = access.session_files(api, kernel + '/1')
                access.require(access.MANIFEST in names, 'Manifest not listed')
                row.update(read='PASS', metadata=actual)
            except Exception as error:  # noqa: BLE001 -- only diagnosed 403 permits a proposed grant
                status = getattr(getattr(error, 'response', None), 'status_code', None)
                access.require(status == 403, 'Unexpected access failure; no grant planned')
                row.update(read='HTTP403', failed_stage=stage, error_type=type(error).__name__)
                missing.append({'account': account, 'user_id': target.user_id})
        rows.append(row)
        atomic_json(OUT / (account + '-diagnosis.private.json'), row)
        print(json.dumps({'account': account, 'read': row['read'], 'stage': stage}), flush=True)
    bindings = bindings_for(before, missing)
    atomic_json(OUT / 'plan.private.json', {'time': access.now(), 'kernel': kernel,
        'version': 1, 'source_account': 'acc21', 'resource': resource, 'before': before,
        'metadata_before': meta, 'missing': missing, 'rows': rows, 'bindings': bindings})
    print(json.dumps({'diagnosed_missing_viewers': len(missing), 'IAM_mutations': 0}))


def execute():
    request, _, _ = access.gates()
    saved = access.load(OUT / 'plan.private.json')
    access.require(saved['kernel'] == request['kernel'] and saved['source_account'] == 'acc21',
                   'Wrong saved grant plan')
    access.require(saved['bindings'] == bindings_for(saved['before'], saved['missing']), 'Grant plan changed')
    access.require({t['account'] for t in saved['missing']} <= set(access.ACCOUNTS), 'Unrequested target')
    attempt = OUT / 'attempt.private.json'
    access.require(not attempt.exists(), 'Do not repeat an IAM mutation')
    api = authenticate(access.ROOT, 'acc21')
    with api.build_kaggle_client() as client:
        owner = identify(client)
        access.require(owner.username == request['kernel'].split('/')[0], 'Wrong authenticated owner')
        get = GetIamPolicyRequest.from_dict({'resourceId': saved['resource']})
        before = client.security.iam_client.get_iam_policy(get).to_dict()
        meta_before = metadata(client, {'kind': 'kernels', 'ref': request['kernel']})
        access.require(before == saved['before'], 'Policy changed after dry run')
        access.check_metadata(meta_before, saved['resource']['id'])
        access.check_policy(before, owner.username)
        atomic_json(attempt, {'time': access.now(), 'plan_sha256': access.sha(OUT / 'plan.private.json')})
        if saved['missing']:
            client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({
                'resourceId': saved['resource'], 'policy': {'bindings': saved['bindings']}}))
        after = client.security.iam_client.get_iam_policy(get).to_dict()
        meta_after = metadata(client, {'kind': 'kernels', 'ref': request['kernel']})
    access.require(before['owner'] == after['owner'], 'Owner changed')
    access.require(principals(after) == principals({'bindings': saved['bindings']}), 'Grant scope differs')
    access.require(principals(before) <= principals(after), 'Existing principal lost')
    access.check_metadata(meta_after, saved['resource']['id'])
    access.check_policy(after, owner.username)
    atomic_json(OUT / 'applied.private.json', {'time': access.now(), 'before': before, 'after': after,
        'metadata_after': meta_after, 'plan_sha256': access.sha(OUT / 'plan.private.json'),
        'IAM_mutations': int(bool(saved['missing']))})
    print(json.dumps({'scoped_viewers_added': len(saved['missing']), 'private_version': 1}))


def smoke():
    original = {'bindings': [{'role': 'CANONICAL_ROLE_EDITOR', 'members': [{'group': {'id': 5572999}}]}]}
    new = bindings_for(original, [{'user_id': 99}])
    access.require(principals(original) < principals({'bindings': new}), 'Principals lost')
    access.require(new[0] == original['bindings'][0] and len(original['bindings']) == 1, 'Input mutated')
    for before, rows in [(original, [{'user_id': 99}, {'user_id': 99}]),
                         ({'bindings': new}, [{'user_id': 99}])]:
        try:
            bindings_for(before, rows)
        except ValueError:
            continue
        raise AssertionError('Unsafe grant accepted')
    access.gates()
    print(json.dumps({'grant_scope_smoke': 'PASS', 'network_calls': 0}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('smoke', 'plan', 'execute'))
    args = parser.parse_args()
    {'smoke': smoke, 'plan': plan, 'execute': execute}[args.mode]()

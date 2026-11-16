"""Diagnose private input access and add only the checked job's owned viewer."""
import copy
import json
import sys

from common import ROOT, HERE, load, sha, write, now
from parity_contract import checked_plan, account_allowed, plan_check_path

sys.path[:0] = [str(ROOT / 'outputs/handoff/v22/A/g1/operations-source-v1'),
                str(ROOT / 'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from share_records import metadata, principals
from output_metadata import session_files
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest


def identify(client):
    request = IntrospectTokenRequest()
    request.token = client.api_token
    identity = client.security.oauth_client.introspect_token(request)
    assert identity.active
    return identity


def private_v1(meta):
    assert meta['isPrivate'] and meta['currentVersionNumber'] == 1
    if 'versions' in meta:
        assert [v['versionNumber'] for v in meta['versions']] == [1]


def scoped_bindings(before, target_id):
    assert target_id and before.get('owner')
    assert any(role == 'CANONICAL_ROLE_EDITOR' and kind == 'group' and value == '5572999'
               for role, kind, value in principals(before)), 'Organizer editor missing'
    assert not any(kind == 'user' and value == str(target_id)
                   for _, kind, value in principals(before)), 'Existing user cannot read; diagnose'
    result = copy.deepcopy(before.get('bindings', []))
    viewer = next((b for b in result if b['role'] == 'CANONICAL_ROLE_VIEWER'), None)
    if viewer is None:
        viewer = {'role': 'CANONICAL_ROLE_VIEWER', 'members': []}
        result.append(viewer)
    viewer.setdefault('members', []).append({'user': {'id': target_id}})
    assert principals({'bindings': result}) - principals(before) == {
        ('CANONICAL_ROLE_VIEWER', 'user', str(target_id))}
    return result


def gates(key, name):
    work, dest, receipt, _, _ = checked_plan(key, name)
    account_allowed(receipt['account'])
    source = load(work / 'source-receipt.json')
    resources = [{'kind': kind, 'ref': ref} for kind, refs in
                 [('datasets', source['datasets']), ('kernels', source['kernels'])] for ref in refs]
    return dest / 'private-grants', receipt, resources


def plan(key, name):
    out, receipt, resources = gates(key, name)
    assert not out.exists(), 'Preserve earlier grant diagnosis'
    out.mkdir()
    claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
    owners = {c['kernel_slug'].split('/')[0]: c['account'] for c in claims if c.get('kernel_slug')}
    rows = []
    api = authenticate(ROOT, receipt['account'])
    with api.build_kaggle_client() as target_client:
        target = identify(target_client)
        for item in resources:
            row = dict(item)
            try:
                actual = metadata(target_client, item)
                private_v1(actual)
                if item['kind'] == 'kernels':
                    assert 'release/release.json' in session_files(api, item['ref'] + '/1')
                row.update(action='ALREADY_READABLE', metadata=actual)
            except Exception as error:
                assert getattr(getattr(error, 'response', None), 'status_code', None) == 403, 'Only actual403 permits a grant'
                owner_account = owners[item['ref'].split('/')[0]]
                assert owner_account != 'acc13'
                owner_api = authenticate(ROOT, owner_account)
                with owner_api.build_kaggle_client() as owner_client:
                    owner = identify(owner_client)
                    assert owner.username == item['ref'].split('/')[0]
                    before_meta = metadata(owner_client, item)
                    private_v1(before_meta)
                    resource = {'type': 'KAGGLE_RESOURCE_TYPE_' + item['kind'].upper(), 'id': before_meta['id']}
                    before = owner_client.security.iam_client.get_iam_policy(GetIamPolicyRequest.from_dict({'resourceId': resource})).to_dict()
                    assert before['owner']['user']['avatar']['userName'] == owner.username
                row.update(action='ADD_VIEWER_AFTER403', source_account=owner_account, target_user_id=target.user_id,
                           resource=resource, before=before, metadata_before=before_meta,
                           bindings=scoped_bindings(before, target.user_id))
            rows.append(row)
    write(out / 'plan.private.json', {'time': now().isoformat(), 'job': name, 'candidate': key,
          'account': receipt['account'], 'plan_checker_sha256': sha(plan_check_path(name)), 'rows': rows})
    print(json.dumps({'job': name, 'planned_viewers': sum(r['action'] == 'ADD_VIEWER_AFTER403' for r in rows)}))


def apply(key, name):
    out, receipt, resources = gates(key, name)
    saved = load(out / 'plan.private.json')
    assert saved['account'] == receipt['account'] and saved['job'] == name
    assert saved['plan_checker_sha256'] == sha(plan_check_path(name))
    assert [{k: r[k] for k in ('kind', 'ref')} for r in saved['rows']] == resources
    for index, row in enumerate(saved['rows']):
        if row['action'] == 'ALREADY_READABLE':
            continue
        assert row['action'] == 'ADD_VIEWER_AFTER403'
        assert row['bindings'] == scoped_bindings(row['before'], row['target_user_id'])
        api = authenticate(ROOT, row['source_account'])
        with api.build_kaggle_client() as client:
            owner = identify(client)
            assert owner.username == row['ref'].split('/')[0]
            get = GetIamPolicyRequest.from_dict({'resourceId': row['resource']})
            assert client.security.iam_client.get_iam_policy(get).to_dict() == row['before'], 'Policy changed since diagnosis'
            before_meta = metadata(client, row)
            private_v1(before_meta)
            assert before_meta['id'] == row['resource']['id']
            write(out / f'{index}-attempt.private.json', {'time': now().isoformat(), 'plan_sha256': sha(out / 'plan.private.json')})
            client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict(
                {'resourceId': row['resource'], 'policy': {'bindings': row['bindings']}}))
            after = client.security.iam_client.get_iam_policy(get).to_dict()
            assert after['owner'] == row['before']['owner']
            assert principals(after) == principals({'bindings': row['bindings']})
            after_meta = metadata(client, row)
            private_v1(after_meta)
            assert after_meta['id'] == row['resource']['id']
            write(out / f'{index}-applied.private.json', {'time': now().isoformat(), 'after': after, 'metadata': after_meta})
    write(out / 'applied.json', {'time': now().isoformat(), 'job': name, 'status': 'AWAIT_CHECKER',
          'plan_sha256': sha(out / 'plan.private.json')})
    print(json.dumps({'job': name, 'status': 'AWAIT_CHECKER'}))


def check(key, name):
    out, receipt, resources = gates(key, name)
    saved, done = load(out / 'plan.private.json'), load(out / 'applied.json')
    assert done['plan_sha256'] == sha(out / 'plan.private.json')
    assert saved['account'] == receipt['account'] and saved['job'] == done['job'] == name
    assert saved['plan_checker_sha256'] == sha(plan_check_path(name))
    assert [{k: r[k] for k in ('kind', 'ref')} for r in saved['rows']] == resources
    api = authenticate(ROOT, receipt['account'])
    with api.build_kaggle_client() as target_client:
        target = identify(target_client)
        for index, row in enumerate(saved['rows']):
            actual = metadata(target_client, row)
            private_v1(actual)
            if row['kind'] == 'kernels':
                assert 'release/release.json' in session_files(api, row['ref'] + '/1')
            if row['action'] == 'ALREADY_READABLE':
                assert actual['id'] == row['metadata']['id']
                continue
            assert row['target_user_id'] == target.user_id
            applied = load(out / f'{index}-applied.private.json')
            attempt = load(out / f'{index}-attempt.private.json')
            assert attempt['plan_sha256'] == sha(out / 'plan.private.json')
            owner_api = authenticate(ROOT, row['source_account'])
            with owner_api.build_kaggle_client() as client:
                after = client.security.iam_client.get_iam_policy(GetIamPolicyRequest.from_dict({'resourceId': row['resource']})).to_dict()
            assert after == applied['after'] and after['owner'] == row['before']['owner']
            old, new = principals(row['before']), principals(after)
            assert old <= new and new - old == {('CANONICAL_ROLE_VIEWER', 'user', str(target.user_id))}
            assert actual['id'] == row['resource']['id']
    write(out / 'checker.json', {'time': now().isoformat(), 'job': name, 'verdict': 'GO', 'separate_checker': True,
          'plan_sha256': sha(out / 'plan.private.json'), 'dependencies': len(resources), 'GPU_started': False})
    print(json.dumps({'job': name, 'verdict': 'GO', 'separate_checker': True}))


if __name__ == '__main__':
    {'plan': plan, 'apply': apply, 'check': check}[sys.argv[1]](*sys.argv[2:])

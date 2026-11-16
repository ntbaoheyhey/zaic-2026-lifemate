"""Preserve private source identity while granting only the owned export viewer."""
import argparse
import copy
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src', 'outputs/kaggle/group-sharing-20261105-01')]
from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import (
    GetIamPolicyRequest,
    SetIamPolicyRequest,
)
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from requests.exceptions import HTTPError
from share_records import metadata, principals

load = lambda p: json.loads(Path(p).read_text())
stamp = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
write = lambda p, obj: Path(p).write_text(json.dumps(obj, indent=2) + '\n')
os.umask(0o077)


def identify(client):
    request = IntrospectTokenRequest()
    request.token = client.api_token
    identity = client.security.oauth_client.introspect_token(request)
    assert identity.active
    return identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--measurement', action='store_true')
    args = parser.parse_args()
    if args.measurement:
        assert args.job in {'v27lb-soup-g1d-first-c1440-public-01', 'v27lb-soup-g1d-first-c1440-a152-01',
                            'v27lb-soup-g1d-first-g1g-first-public-01', 'v27lb-soup-g1d-first-g1g-first-a152-01'}
        review = load(ROOT / 'outputs/handoff/v22/C' / ('v27C-' + args.job + '-launch-plan.json'))
        assert review['verdict'] == 'GO' and review['job'] == args.job
    work = HERE / ('measurements' if args.measurement else 'exports') / args.job
    pre = load(work / 'preflight.json')
    if args.measurement:
        assert all(pre[key] == review[key] for key in ('job', 'account', 'datasets', 'kernels', 'session'))
    target_account = pre['account']
    assert target_account in load(ROOT / 'outputs/handoff/v22/LANES.json')['lanes']['B']['accounts']
    mapping = load(ROOT / 'kaggle/accounts.local.json')

    def token(account):
        return (Path(mapping[account]).expanduser() / 'access_token').read_text().strip()

    claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
    owners = {c['kernel_slug'].split('/')[0]: c['account'] for c in claims if c.get('kernel_slug')}
    out = work / 'access'
    out.mkdir(exist_ok=True)
    result = []
    with KaggleClient(api_token=token(target_account)) as target_client:
        target = identify(target_client)
        for kind, refs in [('datasets', pre['datasets']), ('kernels', pre['kernels'])]:
            for index, ref in enumerate(refs):
                key = f'{kind}-{index}'
                try:
                    actual = metadata(target_client, {'kind': kind, 'ref': ref})
                    assert actual['isPrivate']
                    result.append({'kind': kind, 'index': index, 'already_readable': True})
                    continue
                except HTTPError as error:
                    if error.response.status_code not in (401, 403):
                        raise
                owner_account = owners[ref.split('/')[0]]
                assert owner_account != 'acc13'
                with KaggleClient(api_token=token(owner_account)) as owner_client:
                    owner = identify(owner_client)
                    assert owner.username == ref.split('/')[0]
                    before_meta = metadata(owner_client, {'kind': kind, 'ref': ref})
                    assert before_meta['isPrivate']
                    resource = {'type': 'KAGGLE_RESOURCE_TYPE_' + kind.upper(), 'id': before_meta['id']}
                    request = GetIamPolicyRequest.from_dict({'resourceId': resource})
                    before = owner_client.security.iam_client.get_iam_policy(request).to_dict()
                    assert before['owner']['user']['avatar']['userName'] == owner.username
                    assert any(m.get('group', {}).get('id') == 5572999 for b in before.get('bindings', [])
                               if b['role'] == 'CANONICAL_ROLE_EDITOR' for m in b.get('members', []))
                    bindings = copy.deepcopy(before.get('bindings', []))
                    present = any(m.get('user', {}).get('id') == target.user_id for b in bindings for m in b.get('members', []))
                    if present:
                        raise ValueError('Target already has explicit access but read fails; diagnose before any mutation')
                    viewer = next((b for b in bindings if b['role'] == 'CANONICAL_ROLE_VIEWER'), None)
                    if viewer is None:
                        viewer = {'role': 'CANONICAL_ROLE_VIEWER', 'members': []}
                        bindings.append(viewer)
                    viewer.setdefault('members', []).append({'user': {'id': target.user_id}})
                    plan = {'time': stamp(), 'kind': kind, 'ref': ref, 'source_account': owner_account,
                            'target_account': target_account, 'target_user_id': target.user_id,
                            'resource': resource, 'before': before, 'bindings': bindings,
                            'source_version': before_meta['currentVersionNumber'], 'private': True}
                    saved = out / (key + '-plan.private.json')
                    if saved.exists():
                        prior = load(saved)
                        for field in ('kind', 'ref', 'source_account', 'target_account', 'target_user_id',
                                      'resource', 'before', 'bindings', 'source_version', 'private'):
                            assert prior[field] == plan[field], 'Source identity or policy changed since dry run'
                    else:
                        assert not args.execute, 'Require a saved dry-run plan before any mutation'
                        write(saved, plan)
                    if args.execute:
                        attempt = out / (key + '-attempt.private.json')
                        assert not attempt.exists(), 'Inspect current state after an earlier mutation attempt'
                        write(attempt, {'time': stamp(), 'resource': resource, 'target_account': target_account})
                        owner_client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict(
                            {'resourceId': resource, 'policy': {'bindings': bindings}}))
                        after = owner_client.security.iam_client.get_iam_policy(request).to_dict()
                        after_meta = metadata(owner_client, {'kind': kind, 'ref': ref})
                        assert before['owner'] == after['owner'] and principals(before) <= principals(after)
                        assert after_meta['isPrivate'] and after_meta['currentVersionNumber'] == before_meta['currentVersionNumber']
                        actual = metadata(target_client, {'kind': kind, 'ref': ref})
                        assert actual['isPrivate'] and actual['currentVersionNumber'] == before_meta['currentVersionNumber']
                        write(out / (key + '-verified.private.json'), {'time': stamp(), 'before': before, 'after': after})
                    result.append({'kind': kind, 'index': index, 'source_account': owner_account,
                                   'scoped_viewer': 'VERIFIED' if args.execute else 'PLANNED'})
    write(out / ('verified.json' if args.execute else 'plan.json'), {'time': stamp(), 'account': target_account,
                                                                  'rows': result, 'GPU_started': False})
    print(json.dumps({'account': target_account, 'execute': args.execute, 'dependencies': result, 'GPU_started': False}))


if __name__ == '__main__':
    main()

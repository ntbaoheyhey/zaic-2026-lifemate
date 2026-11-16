"""Repair exact WPL inference reads for owned acc14/acc16; preserve version/privacy."""
import copy
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src',
    'outputs/handoff/v22/A/g1/operations-source-v1',
    'outputs/kaggle/group-sharing-20261105-01')]
from lifemate.run_io import atomic_json
from share_records import metadata, principals
from v25_collect import authenticate
from v25_launch import read_dataset_file
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

load = lambda p: json.loads(Path(p).read_text())
now = lambda: datetime.now().astimezone().isoformat()
origin = load(root / 'outputs/kaggle/v25a-f4-0163eab2c0-both-01/launch/kernel-metadata.json')
refs = [ref for ref in origin['dataset_sources'] if not ref.endswith('-input')]
assert len(refs) == 1
ref = refs[0]
claim = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims']
             if c['job'] == 'v23b-wpl-all-export-publish-02')
assert claim['account'] == 'acc20' and claim['status'] == 'done'
publication = load(root / 'outputs/handoff/v22/v23b-wpl-all-export-02-inference-candidate.json')
assert publication['dataset_slug'] == ref and publication['dataset_version'] == 1
pre = load(root / 'outputs/kaggle/v26a-g1g-first-public-01/launch/cpu-preflight.json')
expected = pre['checkpoint_spec']['asr_sha256']['config.json']
out = root / 'work/v27/wpl-access-acc14-acc16'
out.mkdir(parents=True, exist_ok=True)

def identity(client):
    req = IntrospectTokenRequest()
    req.token = client.api_token
    result = client.security.oauth_client.introspect_token(req)
    assert result.active
    return result

rows = []
for account in ('acc16', 'acc14'):
    target_api = authenticate(root, account)
    with target_api.build_kaggle_client() as client:
        target = identity(client)
    owner_api = authenticate(root, 'acc20')
    with owner_api.build_kaggle_client() as client:
        owner = identity(client)
        assert owner.username == ref.split('/')[0]
        before_meta = metadata(client, {'kind': 'datasets', 'ref': ref})
        assert before_meta['isPrivate'] and before_meta['currentVersionNumber'] == 1
        get = GetIamPolicyRequest.from_dict({'resourceId': {
            'type': 'KAGGLE_RESOURCE_TYPE_DATASETS', 'id': before_meta['id']}})
        before = client.security.iam_client.get_iam_policy(get).to_dict()
        assert before['owner']['user']['avatar']['userName'] == owner.username
        bindings = copy.deepcopy(before.get('bindings', []))
        changed = False
        if not any(m.get('user', {}).get('id') == target.user_id
                   for binding in bindings for m in binding.get('members', [])):
            viewer = next((b for b in bindings if b['role'] == 'CANONICAL_ROLE_VIEWER'), None)
            if viewer is None:
                viewer = {'role': 'CANONICAL_ROLE_VIEWER', 'members': []}
                bindings.append(viewer)
            viewer.setdefault('members', []).append({'user': {'id': target.user_id}})
            attempt = out / (account + '-attempt.private.json')
            assert not attempt.exists(), 'Reconcile a previous grant before repeating'
            atomic_json(attempt, {'time': now(), 'before': before, 'requested_bindings': bindings})
            client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({
                'resourceId': get.to_dict()['resourceId'], 'policy': {'bindings': bindings}}))
            changed = True
        after = client.security.iam_client.get_iam_policy(get).to_dict()
        after_meta = metadata(client, {'kind': 'datasets', 'ref': ref})
        assert before['owner'] == after['owner'] and principals(before) <= principals(after)
        assert after_meta['id'] == before_meta['id'] and after_meta['isPrivate']
        assert after_meta['currentVersionNumber'] == 1
        assert any(m.get('group', {}).get('id') == 5572999
                   for b in after['bindings'] if b['role'] == 'CANONICAL_ROLE_EDITOR'
                   for m in b.get('members', []))
        atomic_json(out / (account + '-policy.private.json'), {'before': before, 'after': after})
    target_api = authenticate(root, account)
    with target_api.build_kaggle_client() as client:
        assert identity(client).username == target.username
        detail = metadata(client, {'kind': 'datasets', 'ref': ref})
        assert detail['isPrivate'] and detail['currentVersionNumber'] == 1
    read_dataset_file(target_api, metadata, ref, 'config.json', expected, out / account)
    row = {'time': now(), 'account': account, 'private': True, 'version': 1,
           'scoped_viewer_added': changed, 'existing_principals_preserved': True,
           'organizer_group_editor_preserved': True, 'config_sha256': expected,
           'pinned_config_read': True, 'weights_downloaded': False}
    rows.append(row)
    atomic_json(out / 'verified.json', rows)
    print(json.dumps(row), flush=True)

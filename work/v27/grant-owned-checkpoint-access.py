"""Grant exact G1d final checkpoint reads, preserving exact versions and IAM."""
import copy
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'src'), str(ROOT / 'outputs/handoff/v22/A/g1/operations-source-v1'), str(ROOT / 'outputs/kaggle/group-sharing-20261105-01')]
from share_records import metadata, principals
from v25_collect import authenticate
from lifemate.run_io import atomic_json
from v26a_kaggle import checkpoint_reads, sealed, current_review, require_account

os.umask(0o077)
load = lambda p: json.loads(Path(p).read_text())
bus = ROOT / 'outputs/handoff/v22'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--assignments', nargs='+')
parser.add_argument('--tag', default='g1d-final')
parser.add_argument('--source-only', action='store_true')
args = parser.parse_args()
assert re.fullmatch(r'[a-z0-9-]+', args.tag)
assignments = [tuple(x.split('=')) for x in args.assignments] if args.assignments else [('v26a-g1d-final-public-01', 'acc12'), ('v26a-g1d-final-a152-01', 'acc21')]
claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
mapping = load(ROOT / 'kaggle/accounts.local.json')
destination = ROOT / ('work/v27/' + args.tag + '-checkpoint-source-access')
destination.mkdir(parents=True, exist_ok=True)
summary = []

def token(account):
    return (Path(mapping[account]).expanduser() / 'access_token').read_text().strip()

def identity(client):
    probe = IntrospectTokenRequest()
    probe.token = client.api_token
    result = client.security.oauth_client.introspect_token(probe)
    assert result.active
    return result

for job, account in assignments:
    require_account(ROOT, account, 'V27')
    launch = ROOT / 'outputs/kaggle' / job / 'launch'
    assert args.source_only or not (launch / 'push-attempt.json').exists()
    plan, pre, _ = sealed(launch)
    current_review(ROOT, plan)
    spec = pre['checkpoint_spec']
    expected_job = spec['job']
    claim = next(c for c in claims if c['job'] == expected_job)
    expected_owner = claim['account']
    require_account(ROOT, expected_owner, 'V27')
    assert claim['session'] in {'V26A', 'V27'}
    assert claim['status'] == 'done' and claim['last_remote_status'] == 'COMPLETE'
    ref, version = claim['kernel_slug'], claim['notebook_version']
    reads = checkpoint_reads(plan, spec)
    name = next(name for name in reads if name.endswith('/adapter/adapter_config.json'))
    expected_sha = reads[name]
    for account in [account]:
        with KaggleClient(api_token=token(account)) as client:
            target = identity(client)
            try:
                initial = metadata(client, {'kind': 'kernels', 'ref': ref})
                readable = initial['isPrivate'] and initial['currentVersionNumber'] == version
            except Exception as error:
                if getattr(getattr(error, 'response', None), 'status_code', None) not in (401, 403):
                    raise
                readable = False
        with KaggleClient(api_token=token(expected_owner)) as client:
            owner = identity(client)
            assert owner.username == ref.split('/')[0]
            before_meta = metadata(client, {'kind': 'kernels', 'ref': ref})
            assert before_meta['isPrivate'] and before_meta['currentVersionNumber'] == version
            get = GetIamPolicyRequest.from_dict({'resourceId': {'type': 'KAGGLE_RESOURCE_TYPE_KERNELS', 'id': before_meta['id']}})
            before = client.security.iam_client.get_iam_policy(get).to_dict()
            assert before['owner']['user']['avatar']['userName'] == owner.username
            bindings = copy.deepcopy(before.get('bindings', []))
            changed = False
            if not readable and not any(m.get('user', {}).get('id') == target.user_id for binding in bindings for m in binding.get('members', [])):
                viewer = next((b for b in bindings if b['role'] == 'CANONICAL_ROLE_VIEWER'), None)
                if viewer is None:
                    viewer = {'role': 'CANONICAL_ROLE_VIEWER', 'members': []}
                    bindings.append(viewer)
                viewer.setdefault('members', []).append({'user': {'id': target.user_id}})
                atomic_json(destination / f'{expected_job}-{account}-attempt.private.json', {'time': datetime.now().astimezone().isoformat(), 'ref': ref, 'before': before, 'requested_bindings': bindings})
                client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId': get.to_dict()['resourceId'], 'policy': {'bindings': bindings}}))
                changed = True
            after = client.security.iam_client.get_iam_policy(get).to_dict()
            after_meta = metadata(client, {'kind': 'kernels', 'ref': ref})
            assert before['owner'] == after['owner'] and principals(before) <= principals(after)
            assert after_meta['id'] == before_meta['id'] and after_meta['isPrivate'] and after_meta['currentVersionNumber'] == version
            assert any(m.get('group', {}).get('id') == 5572999 for b in after.get('bindings', []) if b['role'] == 'CANONICAL_ROLE_EDITOR' for m in b.get('members', []))
            atomic_json(destination / f'{expected_job}-{account}-sharing.private.json', {'ref': ref, 'version': version, 'before': before, 'after': after})
        api = authenticate(ROOT, account)
        with api.build_kaggle_client() as client:
            assert identity(client).username == target.username
            detail = metadata(client, {'kind': 'kernels', 'ref': ref})
            assert detail['isPrivate'] and detail['currentVersionNumber'] == version
        out = destination / expected_job / account
        out.mkdir(parents=True, exist_ok=True)
        paths, cursor = api.kernels_output(ref + '/' + str(version), str(out), file_pattern='^' + re.escape(name) + '$', quiet=True, force=False, page_size=100)
        assert not cursor
        assert any(hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected_sha for path in paths)
        row = {'time': datetime.now().astimezone().isoformat(), 'source_job': expected_job, 'target': account, 'notebook_version': version, 'scoped_viewer_added': changed, 'initial_metadata_readable': readable, 'private': True, 'group_editor_preserved': True, 'metadata_read': True, 'pinned_adapter_config_read': True, 'adapter_config_sha256': expected_sha, 'weights_downloaded': False, 'checkpoint_version_unchanged': True}
        summary.append(row)
        atomic_json(destination / 'verified.json', summary)
        print(json.dumps(row), flush=True)
receipt = bus / ('C/v27C-' + args.tag + '-checkpoint-dependency-access.json')
atomic_json(receipt, {'time': datetime.now().astimezone().isoformat(), 'status': 'VERIFIED_FINAL_CHECKPOINT_READS', 'rows': summary, 'gpu_jobs_started': False})

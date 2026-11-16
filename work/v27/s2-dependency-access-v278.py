"""Verify exact S3 input access on owned accounts, adding scoped viewers only."""
import copy
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts','src',
    'outputs/handoff/v22/A/g1/operations-source-v1','outputs/kaggle/group-sharing-20261105-01')]
from lifemate.run_io import atomic_json
from share_records import metadata, principals
from v25_collect import authenticate
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest
os.umask(0o077)
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
work = root / 'outputs/release/v26-s2-pre/qualification-preparation-v278'
receipt = load(work / 'receipt.json')
out = root / 'work/v27/s2-dependency-access-v278'
out.mkdir(exist_ok=True)
apis, identities = {}, {}

def api_for(account):
    if account not in apis:
        apis[account] = authenticate(root, account)
    return apis[account]

def ident(account):
    if account not in identities:
        with api_for(account).build_kaggle_client() as client:
            req = IntrospectTokenRequest()
            req.token = client.api_token
            value = client.security.oauth_client.introspect_token(req)
            assert value.active
            identities[account] = value
    return identities[account]

def owned_account(username):
    for account in ['acc4','acc19','acc20',*[f'acc{i}' for i in range(1,22) if i not in (4,13,19,20)]]:
        if ident(account).username == username:
            return account
    raise ValueError('Source owner is not one of the authorized owned accounts')

results = []
for target_account in ['acc3','acc19','acc11','acc12','acc14']:
    target = ident(target_account)
    for kind, refs in [('datasets',receipt['datasets']),('kernels',receipt['kernels'])]:
        for index, ref in enumerate(refs):
            key = f'{target_account}-{kind}-{index}'
            try:
                with api_for(target_account).build_kaggle_client() as client:
                    initial = metadata(client, {'kind':kind,'ref':ref})
                readable = True
            except Exception as error:
                if getattr(getattr(error,'response',None),'status_code',None) not in (401,403):
                    raise
                readable = False
            changed = False
            if not readable:
                owner_account = owned_account(ref.split('/')[0])
                with api_for(owner_account).build_kaggle_client() as client:
                    before_meta = metadata(client, {'kind':kind,'ref':ref})
                    assert before_meta['isPrivate']
                    resource = {'type':'KAGGLE_RESOURCE_TYPE_'+kind.upper(),'id':before_meta['id']}
                    req = GetIamPolicyRequest.from_dict({'resourceId':resource})
                    before = client.security.iam_client.get_iam_policy(req).to_dict()
                    assert before['owner']['user']['avatar']['userName'] == ident(owner_account).username
                    bindings = copy.deepcopy(before.get('bindings',[]))
                    if not any(m.get('user',{}).get('id') == target.user_id for b in bindings for m in b.get('members',[])):
                        viewer = next((b for b in bindings if b['role']=='CANONICAL_ROLE_VIEWER'),None)
                        if viewer is None:
                            viewer = {'role':'CANONICAL_ROLE_VIEWER','members':[]}
                            bindings.append(viewer)
                        viewer.setdefault('members',[]).append({'user':{'id':target.user_id}})
                        attempt = out / (key+'-attempt.private.json')
                        assert not attempt.exists(), 'Reconcile the previous mutation before retry'
                        atomic_json(attempt, {'time':now(),'resource':resource,'before':before,'requested_bindings':bindings})
                        client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':resource,'policy':{'bindings':bindings}}))
                        changed = True
                    after = client.security.iam_client.get_iam_policy(req).to_dict()
                    after_meta = metadata(client, {'kind':kind,'ref':ref})
                    assert before['owner'] == after['owner'] and principals(before) <= principals(after)
                    assert after_meta['isPrivate'] and after_meta['currentVersionNumber'] == before_meta['currentVersionNumber']
                    assert any(m.get('group',{}).get('id') == 5572999 for b in after.get('bindings',[]) if b['role']=='CANONICAL_ROLE_EDITOR' for m in b.get('members',[]))
                    atomic_json(out / (key+'-sharing.private.json'),{'before':before,'after':after})
            with api_for(target_account).build_kaggle_client() as client:
                actual = metadata(client, {'kind':kind,'ref':ref})
            assert actual['isPrivate'] and actual['currentVersionNumber'] == 1
            if kind == 'kernels':
                destination = out / target_account
                destination.mkdir(exist_ok=True)
                _, cursor = api_for(target_account).kernels_output(ref+'/1',str(destination),
                    file_pattern=r'^release/release[.]json$',quiet=True,force=False,page_size=100)
                assert not cursor
                assert sha(destination/'release/release.json') == load(work/'source/release.json')['weights_export_sha256']
            row = {'time':now(),'account':target_account,'kind':kind,'source_index':index,
                'private':True,'version':1,'scoped_viewer_added':changed,'access':'PASS'}
            results.append(row)
            atomic_json(out/'verified.json',results)
            print(json.dumps(row),flush=True)
atomic_json(out/'complete.json',{'time':now(),'status':'FIVE_ACCOUNTS_EXACT_INPUT_READS_VERIFIED',
    'preparation_receipt_sha256':sha(work/'receipt.json'),'rows':results,'GPU_jobs_started':False})

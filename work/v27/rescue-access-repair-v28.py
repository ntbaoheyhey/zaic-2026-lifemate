"""Plan/apply/check only missing owned viewers on exact private rescue inputs."""
import argparse
import copy
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/p) for p in ['scripts','src','outputs/kaggle/group-sharing-20261105-01','.worktrees/lb/work/v27lb']]
from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
from repair_export_access import identify
from share_records import metadata,principals
os.umask(0o077)
load=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
now=lambda:datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
write=lambda p,x:p.write_text(json.dumps(x,indent=2)+'\n')
parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['plan','execute','check']);args=parser.parse_args()
folder=root/'work/v27/rescue-access-repair-v28'
prepared=load(root/'outputs/release/v27-g1d-c720/qualification-rescue-v28/receipt.json')
accounts=[r['account'] for r in prepared['jobs']]
owned=load(root/'outputs/handoff/v22/LANES.json')['lanes']['M']['accounts']
assert set(accounts)<=set(owned) and len(set(accounts))==3
mapping=load(root/'kaggle/accounts.local.json')
def client(account):
    assert account in owned
    return KaggleClient(api_token=(Path(mapping[account]).expanduser()/'access_token').read_text().strip())
claims=load(root/'outputs/handoff/kaggle-claims.json')['claims']
owners={c['kernel_slug'].split('/')[0]:c['account'] for c in claims if c.get('kernel_slug')}
if args.mode=='plan':
    assert not folder.exists();folder.mkdir()
    targets={}
    for account in accounts:
        with client(account) as c:
            targets[account]=identify(c).user_id
    rows=[]
    for kind in ['datasets','kernels']:
        for index,ref in enumerate(prepared[kind]):
            key=f'{kind}-{index}'
            missing=[]
            for account in accounts:
                with client(account) as c:
                    try:
                        meta=metadata(c,{'kind':kind,'ref':ref})
                        assert meta['isPrivate'] and meta['currentVersionNumber']==1
                    except Exception as e:
                        assert getattr(getattr(e,'response',None),'status_code',None)==403
                        missing.append({'account':account,'user_id':targets[account]})
            owner_account=owners[ref.split('/')[0]]
            with client(owner_account) as c:
                owner=identify(c)
                assert owner.username==ref.split('/')[0]
                meta=metadata(c,{'kind':kind,'ref':ref})
                assert meta['isPrivate'] and meta['currentVersionNumber']==1
                resource={'type':'KAGGLE_RESOURCE_TYPE_'+kind.upper(),'id':meta['id']}
                policy=c.security.iam_client.get_iam_policy(GetIamPolicyRequest.from_dict({'resourceId':resource})).to_dict()
            assert policy['owner']['user']['avatar']['userName']==owner.username
            assert ('CANONICAL_ROLE_EDITOR','group','5572999') in principals(policy)
            bindings=copy.deepcopy(policy.get('bindings',[]))
            explicit={m['user']['id'] for b in bindings for m in b.get('members',[]) if 'user' in m}
            assert not explicit.intersection(t['user_id'] for t in missing)
            viewer=next((b for b in bindings if b['role']=='CANONICAL_ROLE_VIEWER'),None)
            if missing and viewer is None:
                viewer={'role':'CANONICAL_ROLE_VIEWER','members':[]};bindings.append(viewer)
            if missing:
                viewer.setdefault('members',[]).extend({'user':{'id':t['user_id']}} for t in missing)
            row={'time':now(),'key':key,'ref':ref,'kind':kind,'owner_account':owner_account,'resource':resource,
                'before':policy,'metadata_before':meta,'missing':missing,'bindings':bindings}
            write(folder/(key+'-plan.private.json'),row)
            rows.append(key)
            print(json.dumps({'input':key,'missing_accounts':[t['account'] for t in missing]}),flush=True)
    write(folder/'plan.json',{'time':now(),'keys':rows,'accounts':accounts})
else:
    plan=load(folder/'plan.json')
    checked=[]
    for key in plan['keys']:
        p=folder/(key+'-plan.private.json');row=load(p)
        before=row['before'];planned={'bindings':row['bindings']}
        added={('CANONICAL_ROLE_VIEWER','user',str(t['user_id'])) for t in row['missing']}
        assert {t['account'] for t in row['missing']}<=set(accounts)
        assert principals(planned)==principals(before)|added
        with client(row['owner_account']) as c:
            req=GetIamPolicyRequest.from_dict({'resourceId':row['resource']})
            actual=c.security.iam_client.get_iam_policy(req).to_dict()
            if args.mode=='execute':
                assert actual==before
                attempt=folder/(key+'-attempt.private.json')
                assert not attempt.exists()
                write(attempt,{'time':now(),'plan_sha256':sha(p)})
                if row['missing']:
                    c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':row['resource'],'policy':{'bindings':row['bindings']}}))
                actual=c.security.iam_client.get_iam_policy(req).to_dict()
                write(folder/(key+'-applied.private.json'),{'time':now(),'before':before,'after':actual,'plan_sha256':sha(p)})
            assert actual['owner']==before['owner'] and principals(actual)==principals(before)|added
            meta=metadata(c,{'kind':row['kind'],'ref':row['ref']})
            assert meta['isPrivate'] and meta['currentVersionNumber']==1 and meta['id']==row['resource']['id']
        if args.mode=='check':
            for account in accounts:
                with client(account) as c:
                    actual=metadata(c,{'kind':row['kind'],'ref':row['ref']})
                    assert actual['isPrivate'] and actual['currentVersionNumber']==1
        checked.append({'input':key,'viewers_added':len(added),'private_version':1,'plan_sha256':sha(p)})
        print(json.dumps(checked[-1]),flush=True)
    if args.mode=='check':
        target=root/'outputs/handoff/v22/C/v27C-c720-rescue-access-repair-v28.json'
        assert not target.exists()
        write(target,{'time':now(),'verdict':'GO','separate_checker':True,'scope':'Exact private IAM viewer additions; every target can read all4inputs','rows':checked,'accounts':accounts})

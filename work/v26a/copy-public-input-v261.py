"""Copy exact inference inputs through A credentials without changing D resources."""
import copy
import hashlib
import json
import os
import runpy
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'src'), str(ROOT / 'outputs/handoff/v22/A/g1/operations-source-v1'), str(ROOT / 'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from v25_launch import read_dataset_file, wait_for_created_input
from v26a_kaggle import share
from share_records import metadata, principals
from lifemate.run_io import atomic_json
from autopilot_state import locked

os.umask(0o077)
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
base = ROOT / 'work/v26a/public-input-copy-v261'
bus = ROOT / 'outputs/handoff/v22'
stage = base / 'input'
stage.mkdir(parents=True, exist_ok=True)
source = 'khanhvyk/v25a-f4-0163eab2c0-both-01-input'
archive = base / 'download/v25a-f4-0163eab2c0-both-01-input.zip'
inventory = load(bus / 'A/g1/original-public-input-copy-inventory-v261.json')
expected = {r['name']: r['totalBytes'] for r in inventory['files'] if r['name'].split('/')[0] in ['public-input','p1-public-input']}
with zipfile.ZipFile(archive) as zipped:
    names = {r.filename for r in zipped.infolist() if not r.is_dir()}
    assert set(expected) <= names
    for name, size in expected.items():
        path = (stage / name).resolve()
        assert not Path(name).is_absolute() and '..' not in Path(name).parts and path.is_relative_to(stage.resolve())
        info = zipped.getinfo(name)
        assert info.file_size == size
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(zipped.read(name))
plan = load(ROOT / 'outputs/kaggle/v26a-g1c-first-public-01/launch/plan.local.json')
pins = {'public-input/manifest.json': plan['input_manifest_sha256'], 'p1-public-input/manifest.json': plan['paired_shard']['input_manifest_sha256']}
verified = []
for name, pin in pins.items():
    manifest = stage / name
    assert sha(manifest) == pin
    document = load(manifest)
    assert document['training_eligible'] is False and document['samples'] == 317
    for relative, expected_sha in document['files_sha256'].items():
        path = (manifest.parent / relative).resolve()
        assert path.is_relative_to(manifest.parent.resolve()) and sha(path) == expected_sha
    verified.append({'manifest': name, 'sha256': pin, 'verified_files': len(document['files_sha256']), 'samples': document['samples']})
api = authenticate(ROOT, 'acc2')
with api.build_kaggle_client() as client:
    request = IntrospectTokenRequest(); request.token = client.api_token
    identity = client.security.oauth_client.introspect_token(request)
    assert identity.active
    owner = identity.username
    before = metadata(client, {'kind':'datasets','ref':source})
    assert before['isPrivate'] and before['currentVersionNumber'] == 1
ref = owner + '/zaic26-v26a-public-input-copy-01-input'
atomic_json(stage / 'dataset-metadata.json', {'id':ref,'title':'ZAIC26 v26A exact public inference inputs','licenses':[{'name':'other'}]})
created = base / 'dataset-create.json'
if not created.exists():
    assert not (base / 'dataset-attempt.json').exists(), 'Reconcile dataset attempt before retry'
    atomic_json(base / 'dataset-attempt.json', {'time':datetime.now().astimezone().isoformat(),'ref':ref,'source':source,'verified_manifests':verified})
    api.upload_complete = runpy.run_path(str(ROOT / 'work/v23a/chunked-upload.py'))['upload_complete']
    api.MAX_UPLOAD_RESUME_ATTEMPTS = 3
    result = api.dataset_create_new(str(stage),public=False,quiet=True,convert_to_csv=False,dir_mode='zip').to_dict()
    atomic_json(created,result)
    assert not result.get('error')
atomic_json(base / 'dataset-readiness.json', {'observations':wait_for_created_input(api,ref,load(created))})
share(api,metadata,principals,'datasets',ref,owner,base / 'sharing-organizer.json')
for name,pin in pins.items():
    read_dataset_file(api,metadata,ref,name,pin,base/'owner-read'/Path(name).parent)
origin = base / 'origin';origin.mkdir(exist_ok=True)
original = load(ROOT / 'outputs/kaggle/v25a-f4-0163eab2c0-both-01/launch/kernel-metadata.json')
original['dataset_sources'] = [ref,*[r for r in original['dataset_sources'] if not r.endswith('-input')]]
atomic_json(origin / 'kernel-metadata.json',original)
mapping = load(ROOT / 'kaggle/accounts.local.json')
def token(account):return (Path(mapping[account]).expanduser()/'access_token').read_text().strip()
rows=[]
for account in ['acc11','acc12','acc15','acc21','acc14','acc16']:
    with KaggleClient(api_token=token(account)) as client:
        req=IntrospectTokenRequest();req.token=client.api_token
        target=client.security.oauth_client.introspect_token(req);assert target.active
    with KaggleClient(api_token=token('acc2')) as client:
        detail=metadata(client,{'kind':'datasets','ref':ref});assert detail['isPrivate'] and detail['currentVersionNumber']==1
        get=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_DATASETS','id':detail['id']}})
        before=client.security.iam_client.get_iam_policy(get).to_dict()
        assert before['owner']['user']['avatar']['userName']==owner
        bindings=copy.deepcopy(before.get('bindings',[]));changed=False
        if not any(m.get('user',{}).get('id')==target.user_id for b in bindings for m in b.get('members',[])):
            viewer=next((b for b in bindings if b['role']=='CANONICAL_ROLE_VIEWER'),None)
            if viewer is None:viewer={'role':'CANONICAL_ROLE_VIEWER','members':[]};bindings.append(viewer)
            viewer.setdefault('members',[]).append({'user':{'id':target.user_id}})
            atomic_json(base/f'{account}-sharing-attempt.private.json',{'before':before,'requested_bindings':bindings})
            client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':get.to_dict()['resourceId'],'policy':{'bindings':bindings}}));changed=True
        after=client.security.iam_client.get_iam_policy(get).to_dict()
        assert before['owner']==after['owner'] and principals(before)<=principals(after)
        assert any(m.get('group',{}).get('id')==5572999 for b in after.get('bindings',[]) if b['role']=='CANONICAL_ROLE_EDITOR' for m in b.get('members',[]))
        assert metadata(client,{'kind':'datasets','ref':ref})['isPrivate']
        atomic_json(base/f'{account}-sharing.private.json',{'before':before,'after':after})
    target_api=authenticate(ROOT,account)
    for name,pin in pins.items():read_dataset_file(target_api,metadata,ref,name,pin,base/account/Path(name).parent)
    row={'time':datetime.now().astimezone().isoformat(),'account':account,'scoped_viewer_added':changed,'private':True,'version':1,'pinned_manifest_reads':pins}
    rows.append(row);atomic_json(base/'access-progress.json',rows);print(json.dumps(row),flush=True)
receipt={'time':datetime.now().astimezone().isoformat(),'status':'EXACT_PUBLIC_INFERENCE_INPUT_COPY_VERIFIED','source':source,'source_version':1,'dataset':ref,'version':1,'owner_account':'acc2','manifest_verification':verified,'targets':rows,'origin_metadata':str(origin.relative_to(ROOT)),'original_resource_changed':False,'training_reuse':False,'new_gpu_job':False}
path=bus/'A/g1/public-input-copy-v261.json';atomic_json(path,receipt)
with locked(bus/'A2D.json'):
    d=load(bus/'A2D.json');d['v261_public_input_copy_response']={'time':receipt['time'],'status':receipt['status'],'receipt':str(path.relative_to(ROOT)),'dataset':ref,'version':1,'destination_accounts':['acc14','acc16'],'pinned_manifest_reads':pins,'private':True,'original_resource_changed':False,'training_reuse':False,'message':'Exact A-owned inference-only copy available; D may use this dataset instead of its acc17 original after its normal pinned read guard. A did not operate D credentials for writes.'};atomic_json(bus/'A2D.json',d)

"""Upload the reviewed wave-one inputs privately; this never launches a kernel."""
import copy
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path[:0] = ['outputs/kaggle/group-sharing-20261105-01']
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

load = lambda p: json.loads(Path(p).read_text())
now = lambda: datetime.datetime.now().astimezone().isoformat()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
mapping = load('kaggle/accounts.local.json')
folder = Path(mapping['acc1']).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi(); api.authenticate()
with api.build_kaggle_client() as client:
    request = IntrospectTokenRequest(); request.token = client.api_token
    identity = client.security.oauth_client.introspect_token(request)
    assert identity.active
    owner = identity.username
bus = Path('outputs/handoff/v22')
prepared = load(bus / 'A7-inputs.json')
assert len(prepared['arms']) in {10,11,12} and prepared.get('completed_at')
assert not (bus / 'A7.done').exists()
root = None

def save(name, value):
    path = root / name
    path.write_text(json.dumps(value, indent=2, default=str) + '\n')
    path.chmod(0o600)

source = Path('work/v208-i08/launch.py').read_text()
start = source.index('def share(kind,ref):')
end = source.index("\nwith KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:", start)
def share(kind,ref):
 with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
  m=metadata(c,{'kind':kind,'ref':ref});assert m['isPrivate']
  req=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_'+kind.upper(),'id':m['id']}})
  before=c.security.iam_client.get_iam_policy(req).to_dict();assert before['owner']['user']['avatar']['userName']==owner
  bindings=copy.deepcopy(before.get('bindings',[]));editor=next((b for b in bindings if b['role']=='CANONICAL_ROLE_EDITOR'),None)
  if editor is None:editor={'role':'CANONICAL_ROLE_EDITOR','members':[]};bindings.append(editor)
  if not any(x.get('group',{}).get('id')==5572999 for x in editor.get('members',[])):
   editor.setdefault('members',[]).append({'group':{'id':5572999}})
   c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':req.to_dict()['resourceId'],'policy':{'bindings':bindings}}))
  after=c.security.iam_client.get_iam_policy(req).to_dict();aftermeta=metadata(c,{'kind':kind,'ref':ref})
  assert principals(before)<=principals(after) and before['owner']==after['owner'] and aftermeta['isPrivate']
  assert any(x.get('group',{}).get('id')==5572999 for b in after['bindings'] if b['role']=='CANONICAL_ROLE_EDITOR' for x in b.get('members',[]))
  with KaggleClient(api_token=(Path(mapping['acc1']).expanduser()/'access_token').read_text().strip()) as gc:
   gp=gc.security.iam_client.get_iam_policy(req).to_dict()
   assert any(x.get('group',{}).get('avatar',{}).get('name')=='Zalo AI Challenge 2026' for b in gp['bindings'] for x in b.get('members',[]) if x.get('group',{}).get('id')==5572999)
  save('sharing-'+kind+'.json',{'ref':ref,'private':True,'verified':True,'before':before,'after':after})

uploads = load(bus / 'A7-uploads.json') if (bus / 'A7-uploads.json').exists() else {'session':'A', 'created_at':now(), 'datasets':{}}

def persist():
    uploads['updated_at'] = now()
    path = bus / 'A7-uploads.json'
    temp = path.with_suffix('.tmp'); temp.write_text(json.dumps(uploads, indent=2) + '\n'); temp.replace(path)

def upload(name, files):
    global root
    pins = {p.name: sha(p) for p in sorted(files)}
    content_hash = hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()
    key = name + '-' + content_hash[:12]
    root = Path('outputs/kaggle/v22a-wave1-inputs') / key
    root.mkdir(parents=True, exist_ok=True); root.chmod(0o700)
    dataset = owner + '/v22a-' + key
    old = uploads['datasets'].get(key)
    if old and old.get('verified_private_group'):
        assert old['pins'] == pins
        print(json.dumps({'input':name,'status':'already_uploaded','bytes':old['bytes']}), flush=True)
        return dataset
    stage = Path('work/v22/wave1/upload-staging') / key
    stage.mkdir(parents=True, exist_ok=True)
    for p in files:
        dest = stage / p.name
        if not dest.exists(): os.link(p, dest)
        assert sha(dest) == pins[p.name]
    (stage / 'dataset-metadata.json').write_text(json.dumps({'id':dataset,'title':'ZAIC v22 A '+name+' private inputs','licenses':[{'name':'other'}]})+'\n')
    if (root / 'dataset-create.json').exists():
        result = load(root / 'dataset-create.json')
        assert not result.get('error')
    else:
        assert not (root / 'dataset-attempt.json').exists(), 'Reconcile the recorded attempt before retrying'
        save('dataset-attempt.json', {'time':now(),'ref':dataset,'pins':pins})
        result = api.dataset_create_new(str(stage), public=False, quiet=True, convert_to_csv=False).to_dict()
        save('dataset-create.json', result)
        assert not result.get('error')
    for _ in range(36):
        try:
            ready = json.loads(api.dataset_status(dataset, format='json'))['status'] == 'ready'
        except Exception as error:
            if getattr(getattr(error,'response',None),'status_code',None) != 403: raise
            ready = False
        if ready: break
        time.sleep(2)
    else: raise RuntimeError('Dataset pending; resume after checking its recorded creation')
    share('datasets', dataset)
    listing = api.dataset_list_files(dataset, page_size=100).to_dict()
    save('files.private.json', listing)
    assert not listing.get('nextPageToken')
    listed = {item['name'] for item in listing['datasetFiles']}
    assert set(pins) <= listed
    uploads['datasets'][key] = {'role':name,'ref':dataset,'pins':pins,'verified_private_group':True,'bytes':sum(p.stat().st_size for p in files),'time':now()}
    persist()
    print(json.dumps({'input':name,'status':'private_shared','bytes':uploads['datasets'][key]['bytes']}), flush=True)
    return dataset

shared = Path(prepared['shared_assets'])
assets = sorted(shared.glob('*.zlib'))
eval_files = [p for p in assets if p.name.startswith('v22-assets-evaluation-')]
code_files = [p for p in assets if p.name.startswith('v22-assets-code-')]
pool_files = [p for p in assets if p not in eval_files + code_files]
assert len(eval_files)==1 and len(code_files)==1 and len(pool_files)==6
common = [upload('wave1-'+name, files) for name, files in [('evaluation',eval_files),('code',code_files),('pools',pool_files)]]
for arm, record in prepared['arms'].items():
    job = Path('kaggle/jobs') / record['job']
    assert sha(job / 'plan.local.json') == record['control_sha256']
    control = upload('wave1-'+arm.lower()+'-control', [job / 'input/v22-plan.zlib', job / 'input/v22-worker.py'])
    prepared['arms'][arm]['dataset_sources'] = common + [control]
    prepared['arms'][arm]['status'] = 'PRIVATE_INPUTS_UPLOADED'
    prepared['uploaded_at'] = now()
    path = bus / 'A7-inputs.json'; temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(prepared, indent=2) + '\n'); temp.replace(path)
print(json.dumps({'uploaded_arms':len(prepared['arms']),'gpu_jobs_launched':0}), flush=True)

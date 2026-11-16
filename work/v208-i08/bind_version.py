"""Measure the failed I08 mount contract without allocating a GPU."""
import datetime, hashlib, json, os, sys
from pathlib import Path

sys.path.insert(0,'scripts')
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from kaggle_claims import edit_claims
from share_records import metadata,principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
import copy

account='acc9'
jobid='v20-i08-bind-v1-01'
job=Path('kaggle/jobs')/jobid
root=Path('outputs/kaggle')/jobid/'launch'
assert not root.exists()
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
folder=Path(mapping[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder)
os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi()
api.authenticate()
now=lambda:datetime.datetime.now().astimezone()
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
    req=IntrospectTokenRequest()
    req.token=client.api_token
    ident=client.security.oauth_client.introspect_token(req)
    assert ident.active
    owner=ident.username
source=json.loads(Path('kaggle/jobs/v20-g0-b-03/kernel/kernel-metadata.json').read_text())['id']
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
    assert metadata(client,{'kind':'kernels','ref':source})['isPrivate']
source=source+'/1'
q=api.quota_view().gpu_quota
assert q.time_reserved.total_seconds()==0
inventory=[]
for k in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
    info=json.loads(k.to_json())
    if info.get('lastRunTime') and datetime.datetime.fromisoformat(info['lastRunTime'].replace('Z','+00:00')) < now()-datetime.timedelta(days=2):
        continue
    status=str(api.kernels_status(k.ref).status).split('.')[-1]
    assert status in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}
    inventory.append({'ref':k.ref,'status':status})
pins=json.loads(Path('kaggle/jobs/v20-i08-merge-b-01/plan.local.json').read_text())['adapter_sha256']
code="""import hashlib,json,os,signal,time
from pathlib import Path
started=time.monotonic()
def timeout(*args): raise TimeoutError('Mount diagnostic exceeded180s')
signal.signal(signal.SIGALRM,timeout)
signal.alarm(180)
root=Path('/kaggle/input')
pins=PINS
plain=list(root.rglob('adapter_config.json'))
follow=[]
seen=set()
links=[]
for directory,dirs,files in os.walk(root,followlinks=True):
    p=Path(directory)
    real=str(p.resolve())
    if real in seen:
        dirs[:]=[]
        continue
    seen.add(real)
    if len(seen)>10000: raise RuntimeError('Unexpected mount traversal size')
    for name in dirs:
        d=p/name
        if d.is_symlink(): links.append(str(d.relative_to(root)))
    if 'adapter_config.json' in files: follow.append(p/'adapter_config.json')
def inspect(config):
    rows={}
    for name,expected in pins.items():
        f=config.parent/name
        if not f.is_file():
            rows[name]={'exists':False}
            continue
        with f.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
        rows[name]={'exists':True,'bytes':f.stat().st_size,'sha256':digest,'matches':digest==expected}
    return {'path':str(config.relative_to(root)),'files':rows,'matches':all(x.get('matches',False) for x in rows.values())}
result={'root_entries':[{'name':p.name,'directory':p.is_dir(),'symlink':p.is_symlink()} for p in root.iterdir()],
        'plain_candidates':[inspect(p) for p in plain],
        'following_links_candidates':[inspect(p) for p in follow],
        'directory_symlinks':links,'directories_visited':len(seen),
        'elapsed_seconds':time.monotonic()-started,'gpu_requested':False,'model_loaded':False}
Path('/kaggle/working/mount-probe.json').write_text(json.dumps(result,indent=2))
print(json.dumps({'plain_candidates':len(plain),'following_links_candidates':len(follow),'matching_candidates':sum(x['matches'] for x in result['following_links_candidates'])}))
""".replace('PINS',repr(pins))
compile(code,'mount-probe','exec')
(job/'kernel').mkdir(parents=True)
root.mkdir(parents=True)
def save(name,data): (root/name).write_text(json.dumps(data,indent=2,default=str))
nb={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}],'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':5}
(job/'kernel/notebook.ipynb').write_text(json.dumps(nb))
meta={'id':owner+'/zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':False,'enable_internet':False,'dataset_sources':[],'competition_sources':[],'kernel_sources':[source]}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta))
save('inventory.json',{'time':now().isoformat(),'kernels':inventory,'quota':q.to_dict()})
claim={'account':account,'session':'V20','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=360)).isoformat(),'gpu_hours_estimate':0,'quota_at_claim':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600,'authorization':'USER PRE-APPROVED v20.6','note':'I08 CPU-only source mount/hash diagnostic;180s watchdog;no training/model load or GPU'}
with edit_claims(handoff='research/lifemate/V20-NOW.md') as document:
    assert not any(c['account']==account and c['status'] in {'running','claimed','unavailable'} for c in document['claims'])
    assert not any(c['job']==jobid for c in document['claims'])
    document['claims'].append(claim)
save('claim.json',claim)
save('push-attempt.json',{'time':now().isoformat()})
result=api.kernels_push(str(job/'kernel'),timeout='360',no_run=True).to_dict()
save('push-result.json',result)
assert result['versionNumber']==1
actual=result['ref'].removeprefix('/code/')
assert actual.split('/')[0]==owner
meta['id']=actual
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta))
with edit_claims(handoff='research/lifemate/V20-NOW.md') as document:
    c=next(c for c in document['claims'] if c['job']==jobid)
    c.update(status='done',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=1,gpu_hours_actual=0,note='Private QUICK_SAVE source-binding diagnostic;not executed')
helper=Path('work/v208-i08/launch.py').read_text()
start=helper.index('def share(kind,ref):')
end=helper.index("\nwith KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:",start)
exec(helper[start:end],globals())
share('kernels',actual)
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
    actualmeta=metadata(client,{'kind':'kernels','ref':actual})
    assert actualmeta['isPrivate'] and not actualmeta['enableGpu']
    binding={'job':jobid,'requested_sources':1,'rejected_sources':len(result.get('invalidKernelSources',[])),'attached_sources':len(actualmeta.get('kernelDataSources',[])),'no_run':True,'gpu_hours_actual':0}
    save('binding.json',binding)
    print(json.dumps(binding),flush=True)
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'gpu_enabled':False})
print(json.dumps({'job':jobid,'account':account,'saved_without_execution':True,'gpu_hours_cap':0,'private_shared':True}),flush=True)

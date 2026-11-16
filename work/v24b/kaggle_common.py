"""Scoped operational helpers for authorized v24-B jobs only."""
import copy, datetime, hashlib, json, os, sys, time
from pathlib import Path
sys.path[:0] = ['scripts', 'src', 'outputs/kaggle/group-sharing-20261105-01']
from autopilot_state import locked
from kaggle_claims import edit_claims, eligible_accounts, gpu_batch_limit, inventory_jobs, mark_overlap, observe_remote_status, quota_usage
from lifemate.run_io import atomic_json
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest
BUS=Path('outputs/handoff/v22')
load=lambda p:json.loads(Path(p).read_text())
now=lambda:datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def parity_loan(account):
 loans=load(BUS/'A2B.json').get('released_to_B',[])
 matches=[row for row in loans if row.get('account')==account and row.get('status') in {'LOAN_TO_B_FOR_S1_PARITY','LOANED_TO_B'}]
 assert len(matches)==1, 'Require an explicit current A loan for B S1 parity'
 return matches[0]
def validate_parity_loan(loan,jobid,seconds,at):
 assert jobid.startswith(('v24b-s1-p50-p1-','v24b-s1-c21-013-paired-p1-')), 'Borrowed slot is for the requested S1 shard1 qualification only'
 assert 0<seconds<=loan['runtime_cap_hours']*3600
 start=datetime.datetime.fromisoformat(loan['released_at'])
 end=datetime.datetime.fromisoformat(loan['available_until'])
 assert start<=at and at+datetime.timedelta(seconds=seconds)<=end, 'Preserve A loan boundary'
def authenticate(account):
 if account not in {'acc18','acc19','acc20'}:
  assert account=='acc1', 'Only the explicitly released extra account is enabled'
  parity_loan(account)
 mapping=load('../../kaggle/accounts.local.json')
 folder=Path(mapping[account]).expanduser()
 os.environ['KAGGLE_CONFIG_DIR']=str(folder)
 os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 from kaggle.api.kaggle_api_extended import KaggleApi
 api=KaggleApi();api.authenticate()
 with api.build_kaggle_client() as client:
  req=IntrospectTokenRequest();req.token=client.api_token
  identity=client.security.oauth_client.introspect_token(req);assert identity.active
 return api,identity.username
def share(api,owner,kind,ref,receipt_path):
 with api.build_kaggle_client() as c:
  m=metadata(c,{'kind':kind,'ref':ref});assert m['isPrivate']
  req=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_'+kind.upper(),'id':m['id']}})
  before=c.security.iam_client.get_iam_policy(req).to_dict()
  assert before['owner']['user']['avatar']['userName']==owner
  bindings=copy.deepcopy(before.get('bindings',[]))
  editor=next((b for b in bindings if b['role']=='CANONICAL_ROLE_EDITOR'),None)
  if editor is None:
   editor={'role':'CANONICAL_ROLE_EDITOR','members':[]};bindings.append(editor)
  if not any(x.get('group',{}).get('id')==5572999 for x in editor.get('members',[])):
   editor.setdefault('members',[]).append({'group':{'id':5572999}})
   c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':req.to_dict()['resourceId'],'policy':{'bindings':bindings}}))
  after=c.security.iam_client.get_iam_policy(req).to_dict()
  assert principals(before)<=principals(after) and before['owner']==after['owner']
  assert metadata(c,{'kind':kind,'ref':ref})['isPrivate']
  assert any(x.get('group',{}).get('id')==5572999 for b in after['bindings'] if b['role']=='CANONICAL_ROLE_EDITOR' for x in b.get('members',[]))
 atomic_json(receipt_path,{'private':True,'group_editor_verified':True,'time':now().isoformat(),'ref':ref})
def launch(account,jobid,api,owner,*,gpu,kernels,datasets,seconds,note,attempt=1):
 job=Path('kaggle/jobs')/jobid;out=Path('outputs/kaggle')/jobid/'launch';out.mkdir(parents=True,exist_ok=True)
 assert jobid.startswith('v24b-')
 borrowed=account not in {'acc18','acc19','acc20'}
 if borrowed:validate_parity_loan(parity_loan(account),jobid,seconds,now())
 assert (job/'kernel/notebook.ipynb').stat().st_size < 1_000_000, 'Kaggle source exceeds 1MB; compress the exact source before claiming/pushing'
 assert type(attempt) is int and 1 <= attempt <= 3
 assert not (out/'push-attempt.json').exists(),'Reconcile previous push; never repeat blindly'
 meta={'id':owner+'/zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':gpu,'enable_internet':True,'dataset_sources':datasets,'competition_sources':[],'kernel_sources':kernels}
 atomic_json(job/'kernel/kernel-metadata.json',meta)
 with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
  assert not any(c['job']==jobid for c in d['claims'])
  q=api.quota_view().gpu_quota
  remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
  estimate=seconds/3600 if gpu else 0
  inventory=[];live_active=[]
  for k in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
   if not k.ref:continue
   try: status=str(api.kernels_status(k.ref).status).split('.')[-1]
   except Exception as e:
    if getattr(getattr(e,'response',None),'status_code',None)!=404:raise
    status='NO_SAVED_SESSION_404'
   row={'ref':k.ref,'status':status}
   if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
    with api.build_kaggle_client() as client:m=metadata(client,{'kind':'kernels','ref':k.ref})
    if status=='NO_SAVED_SESSION_404' and m.get('currentVersionNumber') is None:
     assert datetime.datetime.fromisoformat(m['lastRunTime'].replace('Z','+00:00'))<now()-datetime.timedelta(days=1)
     row['preserved_unsaved']=True
    elif status in {'RUNNING','QUEUED'}:live_active.append(k.ref)
    else:raise RuntimeError('Live account has an unresolved session; preserve it')
   inventory.append(row)
  active_jobs=inventory_jobs(d,account,live_active,sessions={'V23B','V24B'})
  if borrowed:
   validate_parity_loan(parity_loan(account),jobid,seconds,now())
   assert not active_jobs, 'A lent one session only; measured two-session capacity applies to B owned accounts'
  live_status={row['ref']:row['status'] for row in inventory}
  for current in d['claims']:
   if current['account']==account and current['job'] in active_jobs:
    observe_remote_status(current,live_status[current['kernel_slug']],at=now())
  evidence={account:{'inventory_idle':not live_active,'inventory_verified':True,'inventory_active_jobs':active_jobs,'gpu_verified':True,'gpu_hours_remaining':remaining}}
  assert account in eligible_accounts(d,'V24B',{account:estimate},evidence), 'Measured session limit or combined remaining quota does not permit launch'
  atomic_json(out/'inventory.json',{'time':now().isoformat(),'remaining_hours':remaining,'quota':q.to_dict(),'kernels':inventory,'active_jobs':active_jobs,'gpu_batch_concurrent':gpu_batch_limit(),'quota_margin_hours':1.0})
  claim={'account':account,'session':'V24B','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=seconds)).isoformat(),'gpu_hours_estimate':estimate,'quota_at_claim':remaining,'authorization':'USER-APPROVED v24-B','attempt':attempt,'gpu_enabled':gpu,'note':note}
  mark_overlap(d,claim)
  d['claims'].append(claim);atomic_json(out/'claim.json',claim)
 atomic_json(out/'push-attempt.json',{'time':now().isoformat(),'notebook_sha256':sha(job/'kernel/notebook.ipynb')})
 args={'timeout':str(seconds)}
 if gpu:args['acc']='NvidiaTeslaT4'
 result=api.kernels_push(str(job/'kernel'),**args).to_dict()
 atomic_json(out/'push-result.json',result)
 assert result.get('versionNumber')==1 and not result.get('error')
 assert not result.get('invalidDatasetSources') and not result.get('invalidKernelSources')
 actual=result['ref'].removeprefix('/code/')
 with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
  c=next(c for c in d['claims'] if c['job']==jobid)
  c.update(status='running',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
 share(api,owner,'kernels',actual,out/'privacy.json')
 print(json.dumps({'job':jobid,'status':'RUNNING','gpu':gpu,'private_group_shared':True,'quota_before':remaining}),flush=True)
 return actual

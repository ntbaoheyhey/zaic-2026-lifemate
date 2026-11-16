import datetime,json,os,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
job='v20-acc13-gpu-smoke-01'
claim=next(c for c in json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'] if c['job']==job)
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())['acc13']).expanduser()
os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
os.environ['KAGGLE_CONFIG_DIR']=str(folder)
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
status=api.kernels_status(claim['kernel_slug'])
assert str(status.status).split('.')[-1]=='ERROR'
out=Path('outputs/kaggle')/job/'collected';out.mkdir(exist_ok=True)
(out/'terminal-status.json').write_text(json.dumps(status.to_dict(),indent=2,default=str)+'\n')
try:
 files,page=api.kernels_output(claim['kernel_slug']+'/1',str(out),file_pattern='(^account-smoke.json$|.*[.]log$)',force=False,quiet=True)
 download={'files':[Path(f).name for f in files],'has_next_page':bool(page)}
except Exception as e:
 download={'error_type':type(e).__name__,'http_status':getattr(getattr(e,'response',None),'status_code',None)}
q=api.quota_view().gpu_quota;remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
actual=claim['quota_at_claim']-remaining
now=datetime.datetime.now().astimezone().isoformat()
r={'job':job,'account':'acc13','time':now,'status':'ERROR','gpu_runtime_verified':False,'gpu_hours_actual':actual,'gpu_hours_remaining':remaining,'cap_hours':.1,'cap_pass':actual<=.1,'private':True,'private_group_editor_verified':False,'group_error':'SetIamPolicy HTTP403','download':download}
(out/'collection.json').write_text(json.dumps(r,indent=2)+'\n')
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 c=next(c for c in doc['claims'] if c['job']==job);c.update(status='error',last_remote_status='ERROR',collected_at=now,gpu_hours_actual=actual,quota_remaining_after=remaining,note='CUDA readiness ERROR; private notebook preserved; group sharing denied HTTP403; diagnosis required before another attempt.')
print(json.dumps(r),flush=True)

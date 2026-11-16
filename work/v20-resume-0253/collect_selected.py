"""Collect terminal v20 job evidence only; weights remain on Kaggle."""
import argparse,datetime,json,os,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
p=argparse.ArgumentParser();p.add_argument('--job',required=True);args=p.parse_args();job=args.job
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'];claim=next(c for c in claims if c['job']==job)
assert job.startswith('v20-') and claim['status'] in ['running','claimed']
output=Path('outputs/kaggle')/job/'collected';receipt=output/'collection.json';assert not receipt.exists()
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());folder=Path(mapping[claim['account']]).expanduser();os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip();os.environ['KAGGLE_CONFIG_DIR']=str(folder)
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate();status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
assert status in ['COMPLETE','ERROR','CANCEL_ACKNOWLEDGED','CANCELLED'],status
output.mkdir(parents=True,exist_ok=True);version=claim['kernel_slug']+'/'+str(claim['notebook_version']);token=None;downloaded=[]
while True:
 names,token=api.kernels_output(version,path=str(output),file_pattern=r'^(?!.*-attempts/).*\.(json|jsonl|log|txt|csv)$',quiet=True,page_token=token,page_size=100)
 downloaded+=names
 if not token:break
assert not any(p.suffix in ['.safetensors','.bin','.pt','.pth'] for p in output.rglob('*'))
q=api.quota_view().gpu_quota;remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
actual=claim['quota_at_claim']-remaining
now=datetime.datetime.now().astimezone().isoformat();r={'time':now,'job':job,'remote_status':status,'notebook_version':claim['notebook_version'],'quota_remaining':remaining,'gpu_hours_actual':actual if actual>=0 else None,'gpu_hours_basis':'exclusive-account quota delta; null on quota reset','files':sorted(str(p.relative_to(output)) for p in output.rglob('*') if p.is_file()),'weights_downloaded':False};receipt.write_text(json.dumps(r,indent=2)+'\n')
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 c=next(c for c in doc['claims'] if c['job']==job);c.update(status='done',last_remote_status=status,completed_at=now,gpu_hours_actual=r['gpu_hours_actual'],quota_remaining_after=remaining,next_status_after=None,collection_evidence=str(receipt))
print(json.dumps({k:v for k,v in r.items() if k!='files'}))

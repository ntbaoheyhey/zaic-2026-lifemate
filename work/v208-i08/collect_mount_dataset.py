import datetime,json,hashlib,os,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
job='v20-i08-mount-dataset-02'
root=Path('outputs/kaggle')/job
collected=root/'collected'
if (collected/'collection.json').exists():
    print(json.dumps({'job':job,'status':'ALREADY_COLLECTED'}))
    raise SystemExit
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
folder=Path(mapping['acc9']).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder)
os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
claim=next(c for c in json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'] if c['job']==job)
status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
    print(json.dumps({'job':job,'status':status}))
    raise SystemExit
files,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(collected),file_pattern=r'^mount-probe[.]json$',quiet=True,page_size=100)
assert not cursor
probe=json.loads((collected/'mount-probe.json').read_text())
passed=(status=='COMPLETE' and len(probe['plain_candidates'])==1 and probe['plain_candidates'][0]['matches']
        and len(probe['following_links_candidates'])==1 and probe['following_links_candidates'][0]['matches'])
assert passed, 'Inspect preserved mount evidence before any GPU launch'
q=api.quota_view().gpu_quota
remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
now=datetime.datetime.now().astimezone().isoformat()
receipt={'time':now,'job':job,'account':'acc9','remote_status':status,'gpu_hours_actual':0,
         'verified_mount':True,'all_three_hashes_match':True,'quota_remaining_after':remaining,
         'files_sha256':{str(Path(p).relative_to(collected)):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in files}}
(collected/'collection.json').write_text(json.dumps(receipt,indent=2)+'\n')
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
    c=next(c for c in doc['claims'] if c['job']==job)
    c.update(status='done',last_remote_status=status,last_verified_at=now,collected_at=now,gpu_hours_actual=0,
             note='CPU dataset mount and all three B03 adapter hashes verified; no model load or GPU.')
print(json.dumps({k:v for k,v in receipt.items() if k!='files_sha256'}))

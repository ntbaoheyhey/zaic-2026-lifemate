"""Independent live version/privacy/attachments audit for each actual W4b push."""
import sys,json
from common import ROOT,HERE,REGISTRY,job,load,sha,write,now
sys.path[:0]=[str(ROOT/'outputs/handoff/v22/A/g1/operations-source-v1'),str(ROOT/'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from share_records import metadata
key,kind=sys.argv[1:];name=job(key,kind);claim=next(c for c in load(ROOT/'outputs/handoff/kaggle-claims.json')['claims'] if c['job']==name)
assert claim['session']=='V27' and claim['notebook_version']==1
folder='exports' if kind=='merge' else ('measurements-s81-account-r03' if key=='s81' else 'measurements')
work=HERE/folder/name;launched=load(work/'launched.json');push=load(work/'launch/push-result.json');meta=load(work/'launch/kernel/kernel-metadata.json');inventory=load(work/'launch/inventory.json')
assert launched['job']==name and launched['account']==claim['account'] and launched['private_group_shared']
assert push['versionNumber']==1 and push['ref'].removeprefix('/code/')==claim['kernel_slug']==meta['id']
assert inventory['inventory_idle'] and not inventory['inventory_gpu_jobs'] and inventory['gpu_hours_remaining']>=claim['gpu_hours_estimate']+1
assert claim['gpu_hours_estimate']==(5 if kind=='public' else 2)
api=authenticate(ROOT,claim['account'])
with api.build_kaggle_client() as client:d=metadata(client,{'kind':'kernels','ref':meta['id']})
assert d['isPrivate'] and d['enableGpu'] and d['currentVersionNumber']==1
assert set(d['datasetDataSources'])==set(meta['dataset_sources']) and set(d['kernelDataSources'])==set(meta['kernel_sources'])
privacy=load(work/('launch/privacy.json' if kind=='merge' else 'launch/sharing-kernel.json'));assert privacy['private'] and privacy['group_editor_verified']
assert sha(work/'launch/kernel/notebook.ipynb')==load(work/'preflight.json')['notebook_sha256']
write(ROOT/'outputs/handoff/v22/C'/('v27C-'+name+'-actual-launch.json'),{'time':now().isoformat(),'verdict':'GO','job':name,'account':claim['account'],'notebook_version':1,'private_group_shared':True,'inventory_sha256':sha(work/'launch/inventory.json'),'push_sha256':sha(work/'launch/push-result.json'),'notebook_sha256':sha(work/'launch/kernel/notebook.ipynb'),'producer_metrics_read':False,'scope':'Actual launch version/privacy/attachments/quota only, no result approval'})
print(json.dumps({'job':name,'verdict':'GO','actual_launch':True}))

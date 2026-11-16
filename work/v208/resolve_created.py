import json,os,sys
from pathlib import Path
from urllib.parse import urlparse
from kagglesdk import KaggleClient
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
for account,jobid in [('acc12','v20-f1-b-01'),('acc10','v20-f2-b-01'),('acc11','v20-g1-b-01')]:
 folder=Path(mapping[account]).expanduser();token=(folder/'access_token').read_text().strip();root=Path('outputs/kaggle')/jobid/'launch'
 with KaggleClient(api_token=token) as c:
  if account=='acc11':
   p=json.loads((root/'dataset-create.json').read_text());ref='/'.join(p['url'].rstrip('/').split('/')[-2:]);requested=json.loads((Path('kaggle/jobs')/jobid/'input/dataset-metadata.json').read_text())['id'];print(account,'refmatch',ref==requested,'refparts',len(p['ref'].split('/')),flush=True)
   try:
    m=metadata(c,{'kind':'datasets','ref':ref});(root/'dataset-resolved.json').write_text(json.dumps({'ref':ref,'metadata':m},indent=2));print('dataset',m['id'],m['isPrivate'],flush=True)
   except Exception as e:print(account,'metadataerror',getattr(e,'response',None).text[:1200] if getattr(e,'response',None) is not None else str(e),flush=True)
  else:
   requested=json.loads((Path('kaggle/jobs')/jobid/'kernel/kernel-metadata.json').read_text())['id']
   for ref in [requested,requested.replace('/notebook-','/')]:
    try:
     m=metadata(c,{'kind':'kernels','ref':ref});(root/'resolved-'+ref.split('/')[-1]+'.json').write_text(json.dumps({'ref':ref,'metadata':m},indent=2));print(account,ref.split('/')[-1],{k:m.get(k) for k in ['id','isPrivate','enableGpu','currentVersionNumber','lastRunTime']},flush=True)
    except Exception as e:print(account,ref.split('/')[-1],'metadataerror',getattr(e,'response',None).text[:1200] if getattr(e,'response',None) is not None else str(e),flush=True)

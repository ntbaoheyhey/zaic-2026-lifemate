"""Fetch only the frozen encoder; verify upstream git/LFS hashes, no model load."""
import hashlib
import json
import shutil
import urllib.request
from pathlib import Path
from autopilot_state import atomic_write, now
from cuda_latency import digest

plan=json.loads(Path('research/lifemate/v11-p-research49-plan.json').read_text())
meta=json.loads(Path('outputs/v11-p/research49-hf-metadata-01.json').read_text())
assert plan['model']==meta['model'] and plan['revision']==meta['revision']
assert shutil.disk_usage('.').free>=200*2**30
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
assert json.loads(Path('outputs/v11-p/p5-monitor-01.json').read_text())['status']=='submission-validated-review-required'
assert json.loads(Path('outputs/release/pipeline-03/verification.json').read_text())['structural_smoke']['structural_smoke']=='PASS'
out=Path(plan['model_directory']);assert not out.exists();out.mkdir()
hashes={}
for f in meta['files']:
 name=f['rfilename'];assert Path(name).name==name
 url=f"https://huggingface.co/{plan['model']}/resolve/{plan['revision']}/{name}"
 target=out/name
 with urllib.request.urlopen(url,timeout=120) as response, target.open('xb') as stream:
  shutil.copyfileobj(response,stream,1024*1024)
 assert target.stat().st_size==f['size'],name
 hashed=digest(target)
 if 'lfs' in f:assert hashed==f['lfs']['sha256'],name
 else:
  raw=target.read_bytes();gitblob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
  assert gitblob==f['blobId'],name
 hashes[name]=hashed
 print(json.dumps({'file':name,'bytes':target.stat().st_size,'upstream_hash_verified':True}),flush=True)
known=json.loads(Path('outputs/v11-p/research32-semantic-feasibility-01.json').read_text())
assert hashes['config.json']==known['config_sha256'] and hashes['README.md']==known['readme_sha256']
atomic_write(out/'download-receipt.json',{'time':now(),'model':plan['model'],'revision':plan['revision'],'sha256':hashes,
 'files_metadata':'outputs/v11-p/research49-hf-metadata-01.json','upstream_git_or_lfs_hashes_verified':True,
 'total_bytes':sum(x['size'] for x in meta['files']),'model_loaded':False})
print(json.dumps({'status':'verified-no-model-load','directory':str(out)}),flush=True)

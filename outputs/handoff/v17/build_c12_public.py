"""Prepare exact C12 public inputs locally; the measured A152 gate is mandatory at launch."""
import hashlib,json,os,shutil,sys,tarfile,tempfile
from pathlib import Path
sys.path[:0]=['scripts','src']
from cuda_latency import verify_bundle
from kaggle_public_shards import prepare_shard
from submission_entrypoint import verify_package
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
release=Path('outputs/handoff/v17/c12-release');pkg=release/'package'
spec=json.loads((release/'release.json').read_text())
verify_package(pkg)
parent=json.loads(Path('outputs/kaggle/v17-c12-appliance-ambiguity-a152-01/preflight.json').read_text())
assert sha(pkg/'package.json')==parent['package_sha256']==spec['package_sha256']
assert sha(release/'release.json')==parent['release_sha256']
assert sha(release/'cuda_release_entrypoint.py')==parent['entrypoint_sha256']
changed=parent['changed_files']
base=Path('outputs/kaggle/v16-s1-pipeline03-a152-03');old=json.loads((base/'preflight.json').read_text())
for panel in ['public-p0','public-p1']:
 jobid='v17-c12-appliance-ambiguity-'+panel+'-01';job=Path('outputs/kaggle')/jobid;job.mkdir(exist_ok=False)
 payload=job/'payload';payload.mkdir();(job/'upload').mkdir();(job/'kernel').mkdir()
 shutil.copytree(release,payload/'release',ignore=shutil.ignore_patterns('*.safetensors','__pycache__','*.pyc'))
 selection=None
 if panel=='a152':
  data=Path('outputs/kaggle/v11-p-retrieval-a152-01/payload/dev-a-input');verify_bundle(data,audio=True)
  shutil.copytree(data,payload/'dev-a-input',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
  panel_sha=sha(data/'bundle.json');samples=152
 else:
  index=int(panel[-1]);selection=prepare_shard(Path(os.environ['LIFEMATE_DATA_ROOT']),payload/'public-input',index)
  assert selection['samples']==317
  (job/'selection.json').write_text(json.dumps(selection,indent=2)+'\n');panel_sha=selection['dataset_sha256'];samples=317
 with tarfile.open(job/'upload/bundle.tar.gz','w:gz') as tar:tar.add(payload,arcname='payload')
 nb=json.loads((base/'kernel/notebook.ipynb').read_text());code=''.join(nb['cells'][0]['source'])
 for before,after in [(base.name,jobid),(old['archive_sha256'],sha(job/'upload/bundle.tar.gz')),(old['release_sha256'],sha(release/'release.json')),(old['package_sha256'],sha(pkg/'package.json'))]:
  assert before in code,before;code=code.replace(before,after)
 if selection:
  code=code.replace("data=stage/'payload/dev-a-input'","data=stage/'payload/public-input'").replace('dev-a-input/bundle.json','public-input/public_test/public_test.jsonl').replace(old['panel_sha256'],panel_sha)
  needle="'--input',str(data/'data'),'--dev-a-bundle',str(data),";assert needle in code;code=code.replace(needle,"'--input',str(data),'--split','public_test',").replace("'samples':152","'samples':317")
 compile(code,'candidate notebook','exec')
 setup=code[code.index('def prepare_release('):code.index("stage=Path('/kaggle/temp/")];ns=dict(Path=Path,sha=sha,tarfile=tarfile,shutil=shutil);exec(setup,ns)
 layouts=[]
 with tempfile.TemporaryDirectory(dir='outputs/handoff/v17') as tmp:
  for compressed in (True,False):
   for nested in (False,True):
    layout=f'archive-{compressed}-nested-{nested}';mount=Path(tmp)/layout/'input';target=mount/('datasets/owner/source/versions/1' if nested else 'source');target.mkdir(parents=True)
    if compressed:(target/'bundle.tar.gz').symlink_to((job/'upload/bundle.tar.gz').resolve())
    else:shutil.copytree(payload,target/'payload')
    staged=ns['prepare_release'](mount,Path(tmp)/layout/'stage');assert sha(staged/'release/package/package.json')==sha(pkg/'package.json');layouts.append(layout)
 nb['cells'][0]['source']=code.splitlines(True);(job/'kernel/notebook.ipynb').write_text(json.dumps(nb,indent=2)+'\n')
 km=json.loads((base/'kernel/kernel-metadata.json').read_text());km.update(id='<KAGGLE_OWNER>/notebook-zaic26-'+jobid,title='ZAIC26 '+jobid,dataset_sources=['<KAGGLE_OWNER>/lifemate-'+jobid])
 (job/'kernel/kernel-metadata.json').write_text(json.dumps(km,indent=2)+'\n')
 receipt={'job':jobid,'samples':samples,'package_sha256':sha(pkg/'package.json'),'release_sha256':sha(release/'release.json'),'entrypoint_sha256':sha(release/'cuda_release_entrypoint.py'),'archive_sha256':sha(job/'upload/bundle.tar.gz'),'notebook_sha256':sha(job/'kernel/notebook.ipynb'),'panel_sha256':panel_sha,'four_layout_preflight':layouts,'changed_files':changed,'labels_uploaded':False,'gold_transcripts_uploaded':False,'replay':'outputs/handoff/v17/c12-replay-summary.json','source_commit':spec['source_commit'],'gate_required_at_launch':True,'gate_parent':'outputs/kaggle/v17-c12-appliance-ambiguity-a152-01'}
 (job/'preflight.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps({'job':jobid,'samples':samples,'package_sha256':receipt['package_sha256']}),flush=True)

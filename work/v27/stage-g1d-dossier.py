"""Stage exact retained G1d lineage source; never mark an incomplete dossier attachable."""
import base64
import copy
import hashlib
import json
import shutil
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root=Path(__file__).resolve().parents[2]
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=root/'outputs/release/v27-s3/g1d-dossier-preparation-r03'
assert not out.exists()
out.mkdir()

def write(name,value):
    path=out/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(value if isinstance(value,bytes) else (json.dumps(value,indent=2)+'\n').encode())
    return sha(path)

old=root/'outputs/handoff/v22/C/reproduction-dossier'
descriptor=load(old/'reproduction.json')
old_manifest=load(old/'manifest.json')
assert sha(old/'reproduction.json')=='11149b1c991b76387e719427c8f1eeb71ff43ca0dda996b1f8fce95659b37e0a'
for name,pin in old_manifest['files_sha256'].items():
    assert sha(old/name)==pin
stages=copy.deepcopy([s for s in descriptor['stages'] if s['id']!='v24b-s1-merge-01'])
for stage in stages:
    for name,pin in stage['source_files_sha256'].items():
        relative='stages/'+stage['id']+'/'+name
        assert sha(old/relative)==pin
        write(relative,(old/relative).read_bytes())
for path in (old/'receipts').rglob('*'):
    if path.is_file():
        write('receipts/inherited/'+str(path.relative_to(old/'receipts')),path.read_bytes())

new=[]
stage_specs=[
    ('v22a-f5-seg02-r02','c00004554',
     root/'work/v22/wave1/upload-staging/v225-assets-85c08d0985e5/v22-assets-code-511db48fc219726a.zlib'),
    ('v26a-g1d-pilot-03','c00000360',
     root/'outputs/kaggle/v26a-g1d-pilot-03/shared-assets/v22-assets-code-6fa39d7569ef75fc.zlib'),
]
for job,checkpoint,bundle in stage_specs:
    jobroot=root/'outputs/kaggle'/job
    plan=load(jobroot/'launch/plan.local.json')
    col=load(jobroot/'collected/collection.json')
    assert col['remote_status']=='COMPLETE'
    claim=next(c for c in load(root/'outputs/handoff/kaggle-claims.json')['claims'] if c['job']==job)
    assert claim['notebook_version']==1
    if job.startswith('v22a-'):
        assert load(jobroot/'launch/attachment.private.json')['currentVersionNumber']==1
    else:
        assert col['notebook_version']==1
    provenance_path=jobroot/'collected/fit/input-provenance.json'
    assert sha(provenance_path)==col['files_sha256']['fit/input-provenance.json']
    provenance=load(provenance_path)
    assert plan['pins']==provenance['file_pins']
    assert plan['config']['pool_pins']==provenance['pool_pins']
    asset=next(a for a in plan['external_assets'] if a['name']==bundle.name)
    assert sha(bundle)==asset['sha256']
    encoded={**json.loads(zlib.decompress(bundle.read_bytes())),**plan['files']}
    sources={}
    for name,value in encoded.items():
        if not name.startswith(('src/','scripts/')) or not name.endswith('.py'):
            continue
        raw=base64.b64decode(value,validate=True)
        assert hashlib.sha256(raw).hexdigest()==plan['pins'][name]
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        sources[name]=write('stages/'+job+'/'+name,raw)
    assert len(sources)>100
    if job.startswith('v22a-'):
        control=root/'work/v22/wave1/upload-staging/v225-f5-s2-240d949761c2'
        raw_plan=zlib.decompress((control/'v22-plan.zlib').read_bytes())
        assert json.loads(raw_plan)==plan
        ready=load(jobroot/'launch/kernel-ready.json')
        assert hashlib.sha256(raw_plan).hexdigest()==ready['plan_sha256']
        recovered=root/'work/v27/f5-original-notebook-v1'
        notebook=(recovered/'exact-launch-notebook.ipynb').read_bytes()
        recovery=load(recovered/'exact-launch-receipt.json')
        assert recovery['remote_version']==1 and recovery['remote_semantically_identical']
        assert recovery['actual_sha256']==ready['notebook_sha256']
        assert hashlib.sha256(notebook).hexdigest()==ready['notebook_sha256']
        worker=(control/'v22-worker.py').read_bytes()
        assert worker==(jobroot/'launch/source-read/v22-worker.py').read_bytes()
    else:
        raw_plan=zlib.decompress((jobroot/'launch/input/v22-plan.zlib').read_bytes())
        assert json.loads(raw_plan)==plan
        pre=load(jobroot/'launch/cpu-preflight.json')
        notebook=(jobroot/'launch/kernel/notebook.ipynb').read_bytes()
        assert hashlib.sha256(notebook).hexdigest()==pre['notebook_sha256']
        assert hashlib.sha256(raw_plan).hexdigest()==pre['plan_sha256']
        worker=(jobroot/'launch/input/v22-worker.py').read_bytes()
        assert hashlib.sha256(worker).hexdigest()==pre['worker_sha256']
    for name,raw in [('notebook.ipynb',notebook),('v22-plan.json',raw_plan),('v22-worker.py',worker)]:
        sources[name]=write('stages/'+job+'/'+name,raw)
    prefix='fit/checkpoints/'+checkpoint+'/'
    receipts={}
    for name in ['training.json','resume-receipt.json','input-provenance.json']:
        p=jobroot/'collected'/prefix/name
        assert sha(p)==col['files_sha256'][prefix+name]
        receipts[name]=write('receipts/'+job+'/'+name,p.read_bytes())
    training=load(jobroot/'collected'/prefix/'training.json')
    resume=load(jobroot/'collected'/prefix/'resume-receipt.json')
    assert resume['fingerprint']==training['state']['fingerprint']
    assert all(resume['files_sha256']['adapter/'+n]==pin for n,pin in training['adapter_sha256'].items())
    sources['input-provenance.json']=write('stages/'+job+'/input-provenance.json',provenance_path.read_bytes())
    new.append({'id':job,'component':'llm','seed':plan['config']['arm']['seed'],
        'depends_on':['v22a-f5-fri-seg01-r02' if job.startswith('v22a-') else 'v22a-f5-seg02-r02'],
        'description':'Exact executed training stage selected at '+checkpoint,
        'selected_checkpoint':checkpoint,'source_files_sha256':sources,
        'output_files_sha256':{prefix+n:pin for n,pin in resume['files_sha256'].items()},
        'selected_state':training['state'],'receipts_sha256':receipts,
        'original_plan_sha256':hashlib.sha256(raw_plan).hexdigest(),
        'original_notebook_sha256':hashlib.sha256(notebook).hexdigest(),
        'source_asset_sha256':asset['sha256'],
        'packages':plan['packages'],'training_config':plan['config']['arm'],
        'external_assets':plan['external_assets'],
        'resource_membership_status':'PENDING_EXACT_DATASET_VERSION_AND_MEMBERSHIP_BINDING',
        'environment':{},'commands':[['python','-m','jupyter','nbconvert','--to','notebook','--execute','notebook.ipynb']],
        'working_directory_requirement':'Use the original Kaggle input mounts and retained bounded notebook; model weights and training pools are external.'})

g1=load(root/'outputs/kaggle/v26a-g1d-pilot-03/launch/plan.local.json')
f5=load(root/'outputs/kaggle/v22a-f5-seg02-r02/collected/fit/checkpoints/c00004554/training.json')
assert g1['init_spec']['adapter_sha256']==f5['adapter_sha256']
assert g1['init_spec']['checkpoint_record_sha256']==sha(root/'outputs/kaggle/v22a-f5-seg02-r02/collected/fit/checkpoints/c00004554/training.json')
assert g1['g1_review']['verdict']=='GO'
write('receipts/G1-data-review.json',g1['g1_review'])
export_root=root/'outputs/release/v27-s3/weights-preparation-r02'
exported=load(root/'outputs/release/v27-s3/weights-export-context/release.json')
source=load(export_root/'source/release.json')
export_sources={}
for name,pin in source['source_sha256'].items():
    assert sha(export_root/'source'/name)==pin
    export_sources[name]=write('stages/v27b-g1d-first-merge-01/'+name,(export_root/'source'/name).read_bytes())
for name in ['notebook.ipynb','plan.local.json']:
    export_sources[name]=write('stages/v27b-g1d-first-merge-01/'+name,(export_root/name).read_bytes())
for name in ['merge-result.json','runtime.json','wall-result.json','terminal.json']:
    write('receipts/v27b-g1d-first-merge-01/'+name,(root/'outputs/kaggle/v27b-g1d-first-merge-01/collected'/name).read_bytes())
write('export-source-index.json',export_sources)
draft={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'status':'EXACT_SOURCE_LINEAGE_STAGED_NOT_YET_ATTACHABLE',
    'complete_attachable':False,'training_data_policy':'train-only',
    'inherited_descriptor_sha256':sha(old/'reproduction.json'),
    'stages':stages+new,'export_job':'v27b-g1d-first-merge-01',
    'inference_files_sha256':{k:v['files_sha256'] for k,v in exported['models'].items()},
    'export_release_sha256':sha(root/'outputs/release/v27-s3/weights-export-context/release.json'),
    'unresolved_fields':['Resolve inherited receipts paths in final descriptor',
        'Verify exact dataset versions/membership and resume inputs for F5-final and G1d',
        'Add complete export stage with exact parent and ASR dependencies',
        'Independent source-policy and complete descriptor review before attachment'],
    'raw_training_data_embedded':False,'model_weights_embedded':False,'public_environment_files_read':False}
write('draft.json',draft)
write('FILES.json',{'files':{str(p.relative_to(out)):{'sha256':sha(p),'bytes':p.stat().st_size}
    for p in sorted(out.rglob('*')) if p.is_file()}})
print(json.dumps({'status':draft['status'],'inherited_stages':len(stages),
    'new_training_stages':len(new),'new_source_files':sum(len(s['source_files_sha256']) for s in new),
    'export_source_files':len(export_sources),'complete_attachable':False}))

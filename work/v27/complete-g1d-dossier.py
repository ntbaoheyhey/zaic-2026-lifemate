"""Complete the exact retained G1d dossier from immutable input and execution receipts."""
import ast
import base64
import copy
import hashlib
import json
import shutil
import sys
import zlib
from datetime import datetime
from pathlib import Path

root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'.worktrees/ship/scripts'),str(root/'.worktrees/ship/src')]
from v22_release_reproduction import validate, instructions
from lifemate.run_io import atomic_json
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
prior=root/'outputs/release/v27-s3/g1d-dossier-preparation-r03'
out=root/'outputs/release/v27-s3/g1d-dossier-complete-r03'
assert not out.exists()
for name,item in load(prior/'FILES.json')['files'].items():
    assert sha(prior/name)==item['sha256']
shutil.copytree(prior,out)
draft=load(prior/'draft.json')
release=load(root/'outputs/release/v27-s3/weights-export-context/release.json')
def put(name,value):
    p=out/name
    p.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(value,bytes):
        p.write_bytes(value)
    else:
        atomic_json(p,value)
    return sha(p)
def remap(value):
    if isinstance(value,dict):
        return {k:remap(v) for k,v in value.items()}
    if isinstance(value,list):
        return [remap(v) for v in value]
    if isinstance(value,str) and value.startswith('receipts/'):
        return 'receipts/inherited/'+value.removeprefix('receipts/')
    return value
stages=[remap(s) if i<10 else copy.deepcopy(s) for i,s in enumerate(draft['stages'])]
uploads={r['ref']:r for r in load(root/'outputs/handoff/v22/A7-uploads.json')['datasets'].values()}
locations={load(p)['id']:p.parent for p in (root/'work/v22/wave1/upload-staging').glob('*/dataset-metadata.json')}

def resource(ref,kind,pins,note):
    assert pins
    return {'url':'https://www.kaggle.com/'+('datasets/' if kind=='datasets' else 'code/')+ref+('/versions/1' if kind=='datasets' else ''),
            'revision':'1','files_sha256':pins,'instructions':note}

for stage in stages[10:]:
    job=stage['id']
    jobroot=root/'outputs/kaggle'/job
    plan=load(jobroot/'launch/plan.local.json')
    runtime=load(jobroot/'collected/fit/input-provenance.json')
    meta_path=root/'work/v27/g1d-resource-metadata'/(job+'.json')
    meta=load(meta_path)
    put('receipts/'+job+'/remote-resources.json',meta_path.read_bytes())
    resources=[]
    needed={a['name']:a['sha256'] for a in plan['external_assets']}
    control=root/'work/v22/wave1/upload-staging/v225-f5-s2-240d949761c2' if job.startswith('v22a-') else jobroot/'launch/input'
    needed.update({name:sha(control/name) for name in ('v22-plan.zlib','v22-worker.py')})
    mounted={}
    memberships=[]
    for item in meta['resources']:
        detail=item['metadata']
        assert detail['isPrivate'] and detail['currentVersionNumber']==1
        if item['kind']!='datasets':
            continue
        assert [v['versionNumber'] for v in detail['versions']]==[1]
        ref=item['ref']
        if ref in uploads:
            row,folder=uploads[ref],locations[ref]
            for name,pin in row['pins'].items():
                assert sha(folder/name)==pin
            files={name:pin for name,pin in row['pins'].items() if name in needed}
            if not files:
                continue
            for name,pin in files.items():
                assert pin==needed[name] and name not in mounted
                mounted[name]=folder/name
        elif ref.endswith(job+'-input'):
            # The temporary upload stage was reclaimed. Retained launch readback,
            # shared assets and executed provenance bind the same version-1 input.
            assert load(jobroot/'launch/dataset-attempt.json')['ref']==ref
            assert load(jobroot/'launch/dataset-create.json')['ref'].removeprefix('/datasets/')==ref
            retained={name:(control/name if name in {'v22-plan.zlib','v22-worker.py'} else jobroot/'shared-assets'/name) for name in needed}
            for name in ('v22-plan.zlib','v22-worker.py'):
                assert (jobroot/'launch/input-read'/name).read_bytes()==(control/name).read_bytes()
            files={name:sha(path) for name,path in retained.items()}
            for name,pin in files.items():
                assert pin==needed[name] and name not in mounted
                mounted[name]=retained[name]
        elif ref.endswith('c00001646-resume'):
            transfer_path=root/'work/v23a/v22a-f5-fri-seg01-r02-checkpoint-transfer/transfer.json'
            transfer=load(transfer_path)
            assert transfer['dataset_ref']==ref
            files={}
            for record in transfer['files']:
                name=transfer['storage_paths'][record['file']]
                assert record['matches_parent_checkpoint'] and record['upload_status']==200
                assert name not in files or files[name]==record['sha256']
                files[name]=record['sha256']
            parent=root/'outputs/kaggle/v22a-f5-fri-seg01-r02/collected/fit/checkpoints/c00001646'
            assert sha(parent/'resume-receipt.json')==plan['resume']['receipt_sha256']
            resume=load(parent/'resume-receipt.json')
            assert resume['next_position']==plan['resume']['next_position']
            for name,pin in resume['files_sha256'].items():
                assert files[Path(name).name]==pin
            put('receipts/'+job+'/resume-transfer.json',transfer_path.read_bytes())
        else:
            assert ref.endswith('zaic26-wpl-all-inference-v23b')
            files=plan['init_spec']['asr_sha256']
        memberships.append({'ref':ref,'files_sha256':files})
        resources.append(resource(ref,'datasets',files,'Mount this exact private version under /kaggle/input. Verify all selected file hashes; preserve the original notebook mount layout.'))
    assert set(mounted)==set(needed)
    expanded={}
    for name,value in plan['files'].items():
        expanded[name]=hashlib.sha256(base64.b64decode(value,validate=True)).hexdigest()
    for asset in plan['external_assets']:
        path=mounted[asset['name']]
        assert sha(path)==asset['sha256']
        for name,value in json.loads(zlib.decompress(path.read_bytes())).items():
            assert name not in expanded
            expanded[name]=hashlib.sha256(base64.b64decode(value,validate=True)).hexdigest()
    assert expanded==plan['pins']==runtime['file_pins']
    assert runtime['pool_pins']==plan['config']['pool_pins']
    for item in meta['resources']:
        if item['kind']!='kernels':
            continue
        ref=item['ref']
        if ref.endswith(plan['init_spec']['job']):
            spec=plan['init_spec']
            prefix='fit/' if not spec['adapter_directory'].startswith('fit/') else ''
            files={prefix+spec['adapter_directory']+'/'+name:pin for name,pin in spec['adapter_sha256'].items()}
            files[prefix+spec['checkpoint_record']]=spec['checkpoint_record_sha256']
            files['fit/input-provenance.json']=spec['training_provenance_sha256']
        else:
            assert job.startswith('v22a-') and ref.endswith('v23b-wpl-export-01')
            files=plan['config']['evaluation_spec']['asr_sha256']
        resources.append(resource(ref,'kernels',files,'Attach the original completed notebook version 1; locate and verify these checkpoint or ASR files before executing the retained notebook.'))
    resources.append({'url':'https://huggingface.co/'+plan['model']['base_model']+'/tree/'+plan['model']['base_revision'],
                      'revision':plan['model']['base_revision'],'files_sha256':runtime['base_pins'],
                      'instructions':'Use this upstream FP16 base revision. The historical MLX identifier is not the GPU training base.'})
    stage.update(resources=resources,resource_membership_status='EXACT_LOCAL_AND_EXECUTED_MEMBERSHIP_WITH_SINGLE_REMOTE_VERSION',
                 input_review_receipt='receipts/'+job+'/input-membership.json',
                 source_availability='included_and_byte_verified')
    put(stage['input_review_receipt'],{'job':job,'status':'PASS_EXACT_INPUT_BINDING','plan_sha256':stage['original_plan_sha256'],
        'runtime_provenance_sha256':sha(jobroot/'collected/fit/input-provenance.json'),
        'files_verified':len(expanded),'resources':memberships,
        'metadata_receipt':'receipts/'+job+'/remote-resources.json','raw_data_embedded':False})
    stage['output_files_sha256']['fit/checkpoints/'+stage['selected_checkpoint']+'/resume-receipt.json']=sha(jobroot/'collected/fit/checkpoints'/stage['selected_checkpoint']/'resume-receipt.json')

merge_id='v27b-g1d-first-merge-01'
prep=root/'outputs/release/v27-s3/weights-preparation-r02'
merge=load(root/'outputs/kaggle'/merge_id/'collected/merge-result.json')
plan=load(prep/'plan.local.json')
source_release=load(prep/'source/release.json')
assert merge['models']==release['models']
assert merge['provenance']['adapter_files_sha256']==plan['spec']['adapter_sha256']
assert merge['provenance']['alpha']==1 and plan['training'] is False and plan['mode']=='merge'
assert merge['models']['asr']['files_sha256']==draft['inference_files_sha256']['asr']
nb=load(prep/'notebook.ipynb')
tree=ast.parse(''.join(nb['cells'][0]['source']))
assignments={n.targets[0].id:n.value for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)}
encoded=ast.literal_eval(assignments['payload'].args[0].args[0].args[0])
payload=json.loads(zlib.decompress(base64.b64decode(encoded,validate=True)))
assert ast.literal_eval(assignments['plan'])==plan
baseline=root/'.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
assert sha(baseline)==payload['baseline_plan_sha256']
base=load(prep/'source/release.json')
baseline_files=json.loads(zlib.decompress(baseline.read_bytes()))['files']
source_files={}
for name,pin in {**source_release['source_sha256'],'release.json':sha(prep/'source/release.json')}.items():
    if name!='release.json':
        raw=payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline_files[name.removeprefix('package/')],validate=True)
        assert hashlib.sha256(raw).hexdigest()==pin
    else:
        raw=payload['release'].encode()
        assert hashlib.sha256(raw).hexdigest()==pin
    mapped='Dockerfile.txt' if name=='Dockerfile' else name
    source_files[mapped]=put('stages/'+merge_id+'/'+mapped,raw)
original_docker=out/'stages'/merge_id/'Dockerfile'
original_docker.unlink()
for name in ('notebook.ipynb','plan.local.json'):
    source_files[name]=put('stages/'+merge_id+'/'+name,(prep/name).read_bytes())
meta_path=root/'work/v27/g1d-resource-metadata'/(merge_id+'.json')
meta=load(meta_path)
put('receipts/'+merge_id+'/remote-resources.json',meta_path.read_bytes())
resources=[]
for item in meta['resources']:
    kind,ref=item['kind'],item['ref']
    assert item['metadata']['isPrivate'] and item['metadata']['currentVersionNumber']==1
    if kind=='datasets':
        assert [v['versionNumber'] for v in item['metadata']['versions']]==[1]
        pins=plan['asr']['files_sha256'] if 'wpl-all-inference' in ref else {payload['baseline_plan_name']:payload['baseline_plan_sha256']}
    else:
        assert ref.endswith('v26a-g1d-pilot-03')
        pins={**{'fit/adapter/'+name:pin for name,pin in plan['spec']['adapter_sha256'].items()},
              'fit/training.json':plan['spec']['checkpoint_record_sha256'],
              'fit/input-provenance.json':plan['spec']['training_provenance_sha256']}
    resources.append(resource(ref,kind,pins,'Mount the original private resource version 1 and verify the selected file hashes. The bootstrap reconstructs source and runs only the recorded inference merge/export.'))
resources.append({'url':'https://huggingface.co/'+plan['model']['base_model']+'/tree/'+plan['model']['base_revision'],
    'revision':plan['model']['base_revision'],'files_sha256':plan['spec']['base_sha256'],
    'instructions':'Download the exact upstream FP16 base revision before the recorded alpha1 merge.'})
stages.append({'id':merge_id,'component':'llm','depends_on':['v26a-g1d-pilot-03','v23b-wpl-all-export-02'],
    'seed':2026,'description':'Recorded alpha1 inference export of G1d c360 with unchanged WPL all5036 epoch4.',
    'source_files_sha256':source_files,'source_commit':source_release['source_commit'],
    'output_files_sha256':{'release/package/models/'+model+'/'+name:pin for model,m in release['models'].items() for name,pin in m['files_sha256'].items()},
    'resources':resources,'environment':{},'commands':[['python','-m','jupyter','nbconvert','--to','notebook','--execute','notebook.ipynb']],
    'original_notebook_sha256':sha(prep/'notebook.ipynb'),'original_plan_sha256':sha(prep/'plan.local.json'),
    'provenance_receipt':'receipts/'+merge_id+'/merge-result.json','source_availability':'included_and_byte_verified'})
descriptor={'format':'v22-training-reproduction','training_data_policy':'train-only','stages':stages,
    'inference_files_sha256':draft['inference_files_sha256'],'complete_attachable':False,
    'status':'EXACT_COMPLETE_DESCRIPTOR_PENDING_INDEPENDENT_SOURCE_REVIEW',
    'source_origin_review_required':True,'training_rerun':False,
    'validation_scope':'Exact source, resource membership/version and checkpoint receipts. Independent source-content review is required before attachment; no runtime/image approval.'}
validate(descriptor,release)
put('reproduction.json',descriptor)
(out/'README.md').write_text(instructions(descriptor))
# Preserve aliases required by unchanged nested historical receipts.
for path in (out/'receipts/inherited').rglob('*'):
    if path.is_file():
        alias=out/'receipts'/path.relative_to(out/'receipts/inherited')
        if not alias.exists():
            alias.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(path,alias)
put('manifest.json',{'time':datetime.now().astimezone().isoformat(),'files_sha256':{str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name not in {'manifest.json','FILES.json','draft.json'}}})
print(json.dumps({'status':descriptor['status'],'stages':len(stages),'source_files':sum(len(s['source_files_sha256']) for s in stages),'complete_attachable':False}))

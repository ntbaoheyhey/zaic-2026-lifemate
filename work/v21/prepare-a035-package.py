"""Overlay only verified BEST WiSE weights onto the retained measured controller."""
import copy,datetime,hashlib,json,re,shutil,subprocess,sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from artifact_copy import copy_artifact
from bake_wiseft import sha
from submission_entrypoint import verify_package
repo=Path.cwd();template=repo/'outputs/handoff/v18/w1-a035-release';baked=repo/'work/v21/p5-baked/model.safetensors';output=repo/'outputs/release/v21-a035-best'
assert not output.exists(),'Never replace a prepared release'
best=json.loads((repo/'research/lifemate/BEST.json').read_text());old=json.loads((template/'package/package.json').read_text());recipe=best['llm']['weight_interpolation'];receipt=json.loads(baked.with_suffix('.bake.json').read_text())
assert best['llm']['model_key']=='qwen3.5-4b' and recipe['variant']=='a035'
assert receipt['alpha']==recipe['alpha_main200']==0.35 and recipe['alpha_b1']==0
assert receipt['base_revision']==best['llm']['base_revision']
assert receipt['main_sha256']=={'model.safetensors':old['files_sha256']['models/llm/model.safetensors']}
assert receipt['sha256']==sha(baked) and receipt['status']=='baked-not-runtime-qualified'
assert old['config']==best['controller_options']
source_run=template/'package/models/llm/run.json';assert sha(source_run)==best['llm']['export_run_sha256']
parent=json.loads(source_run.read_text());assert receipt['parameters']==parent['saved_tensor_elements']
asr_parameters=old['merged_checkpoints']['asr']['parameters'];assert receipt['parameters']<5_000_000_000 and receipt['parameters']+asr_parameters<6_000_000_000
sources={}
for relative,expected in old['files_sha256'].items():
 if relative in {'models/llm/model.safetensors','models/llm/run.json','models/llm/download-manifest.json'}:continue
 source=template/'package'/relative
 if relative=='models/asr/model.safetensors':source=repo/'models/v7-b-asr2-fp16-01/model.safetensors'
 assert source.is_file() and sha(source)==expected,relative
 sources[relative]=source
output.mkdir(parents=True);package=output/'package'
for relative,source in sources.items():
 target=package/relative;target.parent.mkdir(parents=True,exist_ok=True);copy_artifact(source,target)
llm=package/'models/llm';copy_artifact(baked,llm/'model.safetensors')
run=copy.deepcopy(parent)
run.update(created=datetime.datetime.now().astimezone().isoformat(),quality_measured=False,source_export_run_sha256=sha(source_run),exporter_sha256=sha(repo/'scripts/bake_wiseft.py'),method='Pinned global WiSE interpolation after the audited main200 export; base first cast to FP16; FP32 weighted sum cast to FP16. Full stored tensor readback hashes verified.',weight_interpolation=recipe,bake_sha256=sha(baked.with_suffix('.bake.json')),files_sha256={p.name:sha(p) for p in sorted(llm.iterdir()) if p.is_file()})
run['merged_layer_sha256']={name:receipt['tensor_sha256'][name] for name in parent['merged_layer_sha256']};run['merged_layers_verified']=len(run['merged_layer_sha256'])
(llm/'run.json').write_text(json.dumps(run,indent=2)+'\n')
manifest=json.loads((template/'package/models/llm/download-manifest.json').read_text());manifest['conversion']=run
if 'files_sha256' in manifest:manifest['files_sha256']=run['files_sha256']
(llm/'download-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
meta=copy.deepcopy(old)
meta.update(kind='Offline BEST WiSE package; pending exact-package CUDA qualification',best_id=best['id'],source_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),best_commit=best['commit'],training_status='Audited main200 checkpoint with fixed global WiSE alpha0.35',requires_model_download=False,cuda_verified=False,conservative_tensor_total=receipt['parameters']+asr_parameters,source_package_sha256=sha(template/'package/package.json'))
meta['merged_checkpoints']['model']={'kind':'wise-baked','directory':'models/llm','parameters':receipt['parameters'],'license':'Apache-2.0','export_run_sha256':sha(llm/'run.json'),'download_manifest_sha256':sha(llm/'download-manifest.json'),'files_sha256':run['files_sha256'],'source_main_checkpoint':old['merged_checkpoints']['model'],'weight_interpolation':recipe,'bake_sha256':run['bake_sha256']}
meta['files_sha256']={str(p.relative_to(package)):sha(p) for p in sorted(package.rglob('*')) if p.is_file()}
(package/'package.json').write_text(json.dumps(meta,indent=2)+'\n')
verify_package(package)
# Validate with the package's own immutable checker in a fresh import process.
subprocess.run([sys.executable,'-I','-c',"import json,sys;from pathlib import Path;p=Path(sys.argv[1]);sys.path[:0]=[str(p/'scripts'),str(p/'src')];from submission_entrypoint import verify_package;from cuda_audio import verify_checkpoint;m=verify_package(p);a=verify_checkpoint(p/'models/asr',m['asr'],converted=True);l=verify_checkpoint(p/'models/llm',m['model']);assert l['tensor_elements_conservative']<5000000000;assert l['tensor_elements_conservative']+a['tensor_elements_conservative']<6000000000;print(json.dumps({'package_verified':True,'llm':l['tensor_elements_conservative'],'asr':a['tensor_elements_conservative']}))",str(package)],check=True)
release_source=json.loads((template/'release.json').read_text());runtime=release_source['runtime'];image='lifemate-runtime:v21-qwen3-2507';image_id=subprocess.check_output(['docker','image','inspect',image,'--format','{{.Id}}'],text=True).strip();assert re.fullmatch('sha256:[a-f0-9]{64}',image_id)
release={'id':'v21-a035-best','status':'prepared-not-validated','best_id':best['id'],'best_snapshot_sha256':sha(repo/'research/lifemate/BEST.json'),'source_package_sha256':sha(template/'package/package.json'),'package_sha256':sha(package/'package.json'),'backend':release_source['backend'],'runtime':runtime,'runtime_parent_image':image,'runtime_parent_image_id':image_id,'architecture':'linux/amd64','watchdog_seconds':30,'gpu_smoke_passed':False,'gpu_docker_gate_passed':False,'structural_smoke_passed':False,'final_candidate':False,'public_score':best['user_reported_public_observation']['public_score'],'a152_score':best['scores_kaggle']['score'],'bake_sha256':sha(baked.with_suffix('.bake.json')),'created_at':datetime.datetime.now().astimezone().isoformat()}
copy_artifact(template/'cuda_release_entrypoint.py',output/'cuda_release_entrypoint.py');copy_artifact(baked.with_suffix('.bake.json'),output/'bake.json')
release['entrypoint_sha256']=sha(output/'cuda_release_entrypoint.py');(output/'release.json').write_text(json.dumps(release,indent=2)+'\n')
pins={**runtime['packages'],'torch':runtime['torch_version'],'huggingface-hub':'1.10.1','flash-linear-attention':'0.6.0','fla-core':'0.6.0'}
(output/'runtime-constraints.txt').write_text(''.join(f'{k}=={v}\n' for k,v in sorted(pins.items())))
(output/'Dockerfile').write_text(f'''FROM --platform=linux/amd64 {image}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0 LIFEMATE_DATA_ROOT=/data
WORKDIR /opt/lifemate
COPY runtime-constraints.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -c runtime-constraints.txt flash-linear-attention==0.6.0 fla-core==0.6.0
RUN mkdir -p /result && ln -s /result result
COPY package/ package/
COPY release.json cuda_release_entrypoint.py ./
RUN python -c "import json; from cuda_release_entrypoint import verify_runtime; verify_runtime(json.load(open('release.json'))['runtime'], structural=True)"
ENTRYPOINT ["python", "/opt/lifemate/cuda_release_entrypoint.py", "--release", "/opt/lifemate/release.json", "--output", "/result/submission.jsonl"]
''')
(output/'.dockerignore').write_text('**/__pycache__\n**/*.pyc\n*.tar*\n')
(output/'README.md').write_text('# Current BEST a035 package\n\nStatus: prepared; not ready for submission.\n\nThis package preserves the measured controller, ASR2, retrieval bank, and global WiSE alpha0.35. The fixed FP16 weights and source manifests are verified; Docker build, offline CPU smoke, and exact-package CUDA20 remain pending. No public or private examples are training data. The user performs the final Drive upload and solution submission after freeze and checksums.\n')
report={'time':datetime.datetime.now().astimezone().isoformat(),'status':'prepared-not-validated','best_id':best['id'],'package_sha256':release['package_sha256'],'weight_sha256':receipt['sha256'],'llm_parameters':receipt['parameters'],'asr_parameters':asr_parameters,'actual_tensor_total':receipt['parameters']+asr_parameters,'files':len(meta['files_sha256']),'model_loaded':False,'public_data_embedded':False,'source_entrypoint_changed':False,'runtime_parent_image_id':image_id,'gpu_smoke_passed':False}
Path('work/v21/p5-a035-package.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

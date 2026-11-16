import hashlib,json,shutil,subprocess,time
from pathlib import Path
from datetime import datetime
root=Path.cwd();out=root/'outputs/release/v27-s1b';context=out/'context'
load=lambda p:json.loads(Path(p).read_text())
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(name,value):
 value={'time':datetime.now().astimezone().isoformat(),**value};(out/name).write_text(json.dumps(value,indent=2)+'\n');print(json.dumps({'phase':name,**value}),flush=True)
check=load(root/'outputs/handoff/v22/C/v27C-S1b-source.json');assert check['verdict']=='GO'
assert sha(context/'release.json')==check['release_sha256'];assert sha(context/'Dockerfile')==check['dockerfile_sha256']
assert not (out/'build.log').exists(),'Diagnose the saved log before any retry'
free=shutil.disk_usage(root).free/2**30;assert free>=95
runtime='lifemate-runtime:v21-qwen3-2507';tag='lifemate:v27-s1b-real-code-f5c1646-wplall-e4'
inspect=lambda ref:load_json(subprocess.check_output(['docker','image','inspect',ref],text=True))[0]
load_json=json.loads
base=inspect(runtime);assert base['Id']=='sha256:57026284cce1d65140fb02e8bbf617a11bfd592c7031fc90244e9768f0ffca64'
assert (base['Os'],base['Architecture'])==('linux','amd64')
write('seal.json',{'status':'LAYOUT_RESEALED_WITH_CHECKED_INHERITED_PARITY','release_sha256':check['release_sha256'],'dockerfile_sha256':check['dockerfile_sha256'],'source_checker':'outputs/handoff/v22/C/v27C-S1b-source.json','free_gib_before_build':free})
started=time.monotonic()
with (out/'build.log').open('x') as log:
 subprocess.run(['docker','build','--platform','linux/amd64','--pull=false','--build-arg','RUNTIME_IMAGE='+runtime,'--tag',tag,str(context)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=10800)
image=inspect(tag);assert (image['Os'],image['Architecture'])==('linux','amd64')
assert image['Config'].get('Entrypoint') in (None,[]) and image['Config']['Cmd']==['bash','/code/predict.sh']
assert image['RootFS']['Layers'][:len(base['RootFS']['Layers'])]==base['RootFS']['Layers']
write('image-receipt.json',{'image_tag':tag,'image_id':image['Id'],'runtime_image_id':base['Id'],'release_sha256':check['release_sha256'],'dockerfile_sha256':check['dockerfile_sha256'],'seconds':time.monotonic()-started,'free_gib':shutil.disk_usage(root).free/2**30})
command=['docker','run','--rm','--network','none','--entrypoint','sh',image['Id'],'-c','test -d /code && test ! -L /code && test -f /code/predict.sh && test ! -L /code/predict.sh && test -f /code/predict_notebook.ipynb && test -f /code/start_jupyter.sh && test -f /code/training_code/README.md && test -f /code/Dockerfile && test -z "$(find /code -type l -print -quit)"']
subprocess.run(command,check=True,timeout=120)
with (out/'image-payload-verification.log').open('x') as log:
 subprocess.run(['docker','run','--rm','--network','none','--entrypoint','python',image['Id'],'-c',"import sys;sys.path[:0]=['/code/package/scripts','/code/package/src'];from v22_release_entrypoint import verify_release;verify_release('/code');print('SEALED_PAYLOAD_PASS')"],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
write('K1.json',{'verdict':'PASS','image_id':image['Id'],'platform':'linux/amd64','entrypoint':image['Config'].get('Entrypoint'),'cmd':image['Config']['Cmd'],'code_real_directory':True,'no_code_symlinks':True,'required_files':True,'sealed_payload_verified':True,'command':command})

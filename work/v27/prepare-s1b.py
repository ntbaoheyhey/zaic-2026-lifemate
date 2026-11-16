import copy,hashlib,json,shutil,subprocess,sys
from pathlib import Path
from datetime import datetime
root=Path.cwd();ship=root/'.worktrees/ship'
sys.path[:0]=[str(ship/'scripts'),str(ship/'src')]
from v22_release_prepare import dockerfile_recipe
from v20_g1_evaluate import verify_files
from v22_release_reproduction import verify
from lifemate.run_io import atomic_json
s1=root/'outputs/release/v24-solution1-c21-013';out=root/'outputs/release/v27-s1b'
assert not out.exists(),'Preserve an existing S1b attempt'
assert '\nOK (skipped=48)' in (ship/'work/v27/layout-full.log').read_text()
assert (ship/'work/v27/layout-ruff.log').read_text().strip()=='All checks passed!'
free=shutil.disk_usage(root).free/2**30;assert free>=95
sha=lambda p:hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
old=json.loads((s1/'context/release.json').read_text());assert old['status']=='sealed'
verify_files(s1/'context',old['source_sha256'])
out.mkdir();subprocess.run(['cp','-cR',str(s1/'context'),str(out/'context')],check=True)
recipe=dockerfile_recipe();(out/'context/Dockerfile').write_text(recipe)
release=copy.deepcopy(old);release['source_sha256']['Dockerfile']=sha(out/'context/Dockerfile')
atomic_json(out/'context/release.json',release)
verify_files(out/'context',release['source_sha256']);verify(out/'context',release)
commit=subprocess.check_output(['git','-C',str(ship),'rev-parse','HEAD'],text=True).strip()
record={'time':datetime.now().astimezone().isoformat(),'status':'PREPARED_PENDING_SEPARATE_CHECKER','layout_source_commit':commit,'qualified_inference_source_commit':old['source_commit'],'s1_release_sha256':sha(s1/'context/release.json'),'release_sha256':sha(out/'context/release.json'),'dockerfile_sha256':sha(out/'context/Dockerfile'),'free_gib':free,'changed_files':['Dockerfile','release.json'],'s1_parity_sha256':sha(s1/'parity.json'),'full_suite':{'tests':2187,'skipped':48},'targeted_release_tests':132,'regression_tests':5,'ruff':'PASS'}
atomic_json(out/'prepare.json',record)
(out/'STATE.md').write_text(record['time']+' S1b real /code layout rebuild.\nSource commit '+commit+'; qualified inference source '+old['source_commit']+'.\nS1 is preserved byte-for-byte; only the new copy changes Dockerfile and release.json.\nFull2187 tests/48 skipped, targeted132 plus regression5 and Ruff PASS before packaging.\nOriginal S1 static scan FAIL in43.9s; report retained at ../v24-solution1-c21-013/portal-static-check-FAIL.json.\nRuntime /opt/lifemate references are confined to immutable, unused build tools: package/scripts/prepare_cuda_release.py, prepare_pipeline_release.py, prepare_v21_release.py, v22_release_prepare.py and v22_release_build.py. None is imported by the inference entrypoint or notebook.\nHistorical embedded source snapshots remain immutable; every active generator is fixed. New source contexts are generated from the fixed recipe; old qualification snapshots are not modified.\n')
print(json.dumps(record))

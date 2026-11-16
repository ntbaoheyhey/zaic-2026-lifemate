import json,os,shutil,subprocess
from pathlib import Path
from autopilot_state import atomic_write,now
from cuda_latency import digest
from kaggle_preflight import preflight
from prepare_retrieval_audio import qualify
base=Path('outputs/v11-p');job=Path('outputs/kaggle/v11-p-retrieval-a152-01');assert not job.exists()
state=json.loads(Path('outputs/autopilot-state.json').read_text());assert not state['user_paused']
score=json.loads((base/'v11-p-main-mmrquota-audio152-01.score.json').read_text());assert score['audio_to_kaggle_pass'] and score['source_verified']
qual=json.loads((base/'mmr-qualified-arms-01.json').read_text());assert qual==score['qualification'];qualify(['main-mmr-quota'],qual)
ready=json.loads((base/'p3-source-readiness-01.json').read_text());assert digest('outputs/BEST.json')==ready['original_best_sha256'];assert digest(base/'p3-best-fp16-01.json')==ready['best_sha256'];assert shutil.disk_usage('.').free/2**30>=120
plan=json.loads((base/'mmr-p3-staging-command-01.json').read_text())
with (base/'p3-staging-01.log').open('x') as log:subprocess.run(plan['command'],env={**os.environ,'PYTHONPATH':'src:scripts'},stdout=log,stderr=subprocess.STDOUT,check=True)
# The exact first setup cell on four mount layouts; the ASR file is hardlinked,
# and the LLM source here is metadata-only, as required by CPU setup.
check=preflight(job/'kernel/notebook.ipynb',job/'dataset',[base/'p3-preflight-external-01','outputs/kaggle/v8-r-main-merge-fp16-02/results/merged-llm-fp16'])
assert len(check['layouts'])==4 and all(r['passed'] for r in check['layouts']);atomic_write(job/'preflight-ready.json',check)
# Inventory contains only the existing dev-A sanitation; run-time real model staging
# verifies weights on Kaggle. CPU harness exercises final packaged inference bytes.
source=base/'p3-final-cpu2-01.py';cpu=job/'cpu2';cpu.mkdir()
command=['docker','run','--rm','--platform','linux/amd64','--network','none','--mount',f'type=bind,src={job.resolve()}/payload,dst=/staged,readonly','--mount',f'type=bind,src={source.resolve()},dst=/check/cpu2.py,readonly','--mount',f'type=bind,src={cpu.resolve()},dst=/out','-e','PYTHONPATH=/staged/package/src:/staged/package/scripts:/opt/lifemate','--entrypoint','python','lifemate:pipeline-02-main-e5','/check/cpu2.py']
with (cpu/'driver.log').open('x') as log:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=120)
atomic_write(cpu/'driver.json',{'time':now(),'returncode':result.returncode,'script':str(source),'script_sha256':digest(source),'payload_package_sha256':digest(job/'payload/package/package.json'),'image':'lifemate:pipeline-02-main-e5','network':'none','model_loaded':False})
assert result.returncode==0,'CPU2 failed; preserve staged run/logs, do not push'
report=json.loads((cpu/'report.json').read_text());assert report['status']=='PASS' and report['samples']==2 and report['total_environments']==report['total_actual_calls']==4 and report['arms']==['main-e5','main-mmr-quota']
run=json.loads((job/'run.json').read_text());assert check['notebook_sha256']==run['notebook_sha256'];run.update(status='PREPARED-NOT-PUSHED',preflight_layouts=4,cpu2=str(cpu/'report.json'),gpu_budget_seconds=14400,gpu_hours_estimate=4);atomic_write(job/'run.json',run)
atomic_write(job/'local-ready.json',{'time':now(),'status':'PASS','preflight':str(job/'preflight-ready.json'),'cpu2':str(cpu/'report.json'),'package_sha256':run['frozen_package_sha256'],'notebook_sha256':run['notebook_sha256'],'archive_sha256':run['archive_sha256'],'remaining':['freshquota/inventory','atomicclaim','privatedatasetupload','privatekernelpush'],'no_remote_mutation':True})
print(json.dumps({'status':'LOCAL_READY','job':job.name,'preflight_layouts':4,'CPU2cases':4,'source_bytes_frozen':True}))

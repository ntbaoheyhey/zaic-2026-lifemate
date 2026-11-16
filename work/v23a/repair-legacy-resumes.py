"""Repair the loader in immutable A2 attempts without changing training bytes."""
import base64
import copy
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zlib

sys.path[:0] = ['scripts','src']
from lifemate.run_io import atomic_json
from v22_jobs import seal

bus=Path('outputs/handoff/v22')
load=lambda p:json.loads(Path(p).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
stamp=lambda:datetime.now().astimezone().isoformat()
manifest_path=bus/'A7-friday-inputs.json'
manifest=load(manifest_path)
a2_path=bus/'v23A-A2-plan.json'
a2=load(a2_path)
claims=load('outputs/handoff/kaggle-claims.json')['claims']
source=Path('.worktrees/train/scripts/v22_resume.py').read_bytes()
reports=[]
for arm in ['F4','D4','F3','D3','F5','F4s']:
    record=manifest['arms'][arm]
    oldjob='v22a-'+arm.lower()+'-seg02'
    newjob=oldjob+'-r02' if arm!='F4s' else oldjob
    assert record['job']==oldjob
    owned=[c for c in claims if c['job']==oldjob]
    if arm!='F4s':
        assert len(owned)==1 and owned[0]['status']=='failed' and owned[0]['session']=='V23A'
        collection=load(Path('outputs/kaggle')/oldjob/'collected/collection.json')
        assert collection['remote_status']=='ERROR'
        log=(Path('outputs/kaggle')/oldjob/'collected'/('zaic26-'+oldjob+'.log')).read_text()
        assert "cannot import name 'resumed_state'" in log
    else:
        assert not owned
    assert not any(c['job']==newjob for c in claims)
    oldroot=Path('kaggle/jobs')/oldjob
    old=load(oldroot/'plan.local.json')
    shared=Path(record['asr_shared_assets'])
    plan=copy.deepcopy(old)
    asset=next(a for a in plan['external_assets'] if a['name'].startswith('v22-assets-code-'))
    packed=(shared/asset['name']).read_bytes()
    assert sha(packed)==asset['sha256']
    files=json.loads(zlib.decompress(packed))
    prior=base64.b64decode(files['scripts/v22_resume.py'])
    assert sha(prior)==plan['pins']['scripts/v22_resume.py']
    assert b'def resumed_state(' not in base64.b64decode(files['scripts/v22_training.py'])
    # Reproduce the real import failure with the exact sealed code bundle.
    with tempfile.TemporaryDirectory(dir='work/v23a',prefix='sealed-import-') as tmp:
        stage=Path(tmp).resolve()
        for name,encoded in files.items():
            if name.startswith(('scripts/','src/')):
                dest=stage/name
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(base64.b64decode(encoded))
        env={**os.environ,'PYTHONPATH':str(stage/'scripts')+os.pathsep+str(stage/'src'),'PYTHONDONTWRITEBYTECODE':'1'}
        before=subprocess.run([sys.executable,'-c','import v22_resume'],cwd=stage,env=env,capture_output=True,text=True)
        assert before.returncode and "cannot import name 'resumed_state'" in before.stderr
        (stage/'scripts/v22_resume.py').write_bytes(source)
        after=subprocess.run([sys.executable,'-c','import v22_resume; print("SEALED_RESUME_IMPORT_PASS")'],cwd=stage,env=env,capture_output=True,text=True)
        assert after.returncode==0,after.stderr
    files['scripts/v22_resume.py']=base64.b64encode(source).decode()
    raw=zlib.compress(json.dumps(files,sort_keys=True).encode(),9)
    pin=sha(raw)
    filename='v22-assets-code-'+pin[:16]+'.zlib'
    target=shared/filename
    if target.exists(): assert target.read_bytes()==raw
    else:target.write_bytes(raw)
    asset.update(name=filename,sha256=pin)
    plan['pins']['scripts/v22_resume.py']=sha(source)
    plan['job']=newjob
    plan['config']['job']=newjob
    if arm!='F4s':
        plan['retry']={'attempt':2,'parent_failed_job':oldjob,'reason':'Legacy trainer has no resumed_state helper; defer transition import for unchanged-data resumes.','training_steps_in_failed_attempt':0}
    for key in ['arm','pool_pins','pools','planned_updates','charged_seconds','prior_probes','evaluation_spec']:
        assert plan['config'].get(key)==old['config'].get(key),key
    for key in ['resume','init_spec','hard_wall_seconds','friday_extra']:
        assert plan.get(key)==old.get(key),key
    assert {k:v for k,v in plan['pins'].items() if k!='scripts/v22_resume.py'}=={k:v for k,v in old['pins'].items() if k!='scripts/v22_resume.py'}
    output=Path('kaggle/jobs')/newjob
    replace_existing=output.exists()
    temp=Path(tempfile.mkdtemp(dir='work/v23a',prefix='fixed-'+newjob+'-')) if replace_existing else output
    pre=seal(plan,base64.b64decode(plan['files']['scripts/v22_worker.py']),temp)
    evidence={'time':stamp(),'prior_job':oldjob,'prior_loader_sha256':sha(prior),'loader_sha256':sha(source),'real_sealed_import_before':'EXPECTED_IMPORT_ERROR','real_sealed_import_after':'PASS','training_code_and_state_unchanged':True}
    previous=load(oldroot/'cpu-preflight.json')
    atomic_json(temp/'cpu-preflight.json',{**previous,**pre,'passed':True,'resume_loader_compatibility':evidence})
    if replace_existing:
        backup=Path('work/v23a/resume-compat-before')/oldjob
        backup.mkdir(parents=True,exist_ok=False)
        for name in ['input/v22-plan.zlib','input/v22-worker.py','kernel/notebook.ipynb','plan.local.json','preflight.json','cpu-preflight.json']:
            dst=backup/name;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(output/name,dst)
            shutil.copyfile(temp/name,output/name)
        shutil.rmtree(temp)
    record.update(job=newjob,control_sha256=pre['plan_sha256'],status='LOCAL_FRIDAY_PREPARED',shared_assets=plan['external_assets'],resume_loader_compatibility=evidence)
    if arm!='F4s':
        record.setdefault('failed_attempts',[]).append({'job':oldjob,'reason':evidence,'status':'ERROR_BEFORE_TRAINING'})
    for key in ['submitted_at','expected_end']:record.pop(key,None)
    row=next(r for r in a2['batch'] if r['arm']==arm)
    row.update(job=newjob,status='LOCAL_FRIDAY_PREPARED',resume_loader_compatibility=evidence,readiness_receipt='outputs/kaggle/'+newjob+'/launch/kernel-ready.json')
    for key in ['submitted_at','expected_end']:row.pop(key,None)
    reports.append({'arm':arm,'job':newjob,'plan_sha256':pre['plan_sha256'],'resume':plan['resume'],**evidence})
    atomic_json(manifest_path,manifest)
    atomic_json(a2_path,a2)
    print(json.dumps({'arm':arm,'job':newjob,'sealed_import':'PASS','only_loader_code_changed':True}),flush=True)
atomic_json(bus/'v23A-A2-resume-compatibility.json',{'session':'A','time':stamp(),'status':'LOCAL_RESEALED','arms':reports,'gpu_jobs_launched':0})

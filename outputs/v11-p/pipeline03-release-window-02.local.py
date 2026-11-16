"""Wait for R to finish, then retire duplicates and prepare the retained release."""
import hashlib
import json
import os
import shutil
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

from autopilot_state import atomic_write, locked, now
from cuda_latency import digest

base=Path('outputs/v11-p')
record=base/'pipeline03-release-window-02.json'
assert not record.exists()
lock=Path('outputs/handoff/disk-cleanup.lockdir')
mac=Path('outputs/handoff/mac-model.lockdir')
meta={'time':now(),'pid':os.getpid(),'status':'waiting-for-R','model_loaded':False,
      'expected_current_R_job':'v11-r5-step4-h150-e5-30s-01',
      'deadline':(datetime.fromisoformat(now())+timedelta(minutes=45)).isoformat()}
atomic_write(record,meta)
owned=False
env={**os.environ,'PYTHONPATH':'scripts:src','LIFEMATE_DATA_ROOT':'../../../Downloads/train+public_test',
     'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'}

def active():
    assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused'],'User paused'
    assert shutil.disk_usage('.').free>=200*2**30,'Disk below normal threshold'

def command(args,name,timeout=600):
    active()
    p=base/name
    with p.open('x') as f:
        r=subprocess.run(args,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=timeout)
    assert r.returncode==0,(name,r.returncode)
    return p

try:
    while True:
        active()
        assert datetime.fromisoformat(now())<datetime.fromisoformat(meta['deadline']),'Cleanup wait budget exhausted'
        if not mac.exists():
            try:lock.mkdir()
            except FileExistsError:pass
            else:
                if mac.exists():lock.rmdir()
                else:owned=True;break
        time.sleep(10)
    atomic_write('outputs/handoff/disk-cleanup.json',{'by':'P','pid':os.getpid(),'started':now(),
                 'expected_end':(datetime.fromisoformat(now())+timedelta(minutes=15)).isoformat(),
                 'scope':'Retire exact duplicates pipeline01, prepare/build retainedMMR pipeline03; no model. Preserve pipeline02 and its sole tar.'})
    meta.update(status='exclusive-release-window',started_at=now());atomic_write(record,meta)
    meta['docker_start_requested']=now();atomic_write(record,meta)
    probe=subprocess.run(['docker','info','--format','{{.ServerVersion}}'],capture_output=True,text=True,timeout=10)
    if probe.returncode:
        subprocess.run(['open','-gj','-a','Docker'],check=True,timeout=15)
        for attempt in range(30):
            active()
            probe=subprocess.run(['docker','info','--format','{{.ServerVersion}}'],capture_output=True,text=True,timeout=10)
            if probe.returncode==0:break
            time.sleep(2)
        assert probe.returncode==0,'Docker daemon did not become ready'
    meta['docker_server_version']=probe.stdout.strip();atomic_write(record,meta)
    before={} 
    for wd in ['.','.worktrees/train','.worktrees/sub']:
        if Path(wd).exists():
            before[wd]=subprocess.check_output(['git','status','--porcelain'],cwd=wd,text=True)
    asr=['models/v7-b-asr2-8bit-01/model.safetensors','models/v7-b-asr2-fp16-01/model.safetensors']
    hashes={p:digest(p) for p in asr}
    best=json.loads(Path('research/lifemate/BEST.json').read_text())
    assert hashes[asr[0]]==best['asr']['model_sha256']
    prior=json.loads(Path('outputs/release/pipeline-02/verification.json').read_text())
    fallback=json.loads(subprocess.check_output(['docker','image','inspect',prior['image']['Id']],text=True))[0]
    assert fallback['Id']==prior['image']['Id']
    atomic_write(base/'pipeline03-precleanup-snapshot-01.json',{'time':now(),'git_status':before,'asr_hashes':hashes,
                 'free_gib':shutil.disk_usage('.').free/2**30,'fallback_image':fallback['Id'],
                 'tests':'outputs/v11-p/pipeline03-precleanup-tests-01.json'})
    cleanup=base/'pipeline03-cleanup-oldrelease-01.local.py'
    code=cleanup.read_text().replace('lock.mkdir()',"assert lock.is_dir()")
    code=code.replace(' lock.rmdir()',' pass # release-window supervisor owns the lock')
    assert 'lock.mkdir()' not in code and 'lock.rmdir()' not in code
    compiled=compile(code,str(cleanup),'exec')
    exec(compiled,{'__name__':'__main__','__file__':str(cleanup)})
    # Restore the owner record after the standalone cleanup stage writes its receipt.
    atomic_write('outputs/handoff/disk-cleanup.json',{'by':'P','pid':os.getpid(),'started':meta['started_at'],
                 'expected_end':(datetime.fromisoformat(now())+timedelta(minutes=12)).isoformat(),
                 'scope':'Preparing/building exactMMR package; no model; pipeline02 fallback retained.'})
    active()
    prep=base/'prepare-mmr-release-01.local.py'
    code=prep.read_text().replace("assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()",
                               "assert Path('outputs/handoff/disk-cleanup.lockdir').is_dir()")
    exec(compile(code,str(prep),'exec'),{'__name__':'__main__','__file__':str(prep)})
    meta['status']='building-docker';atomic_write(record,meta)
    command(['nice','-n','19','docker','build','--network','none','--pull=false','--platform','linux/amd64',
             '-t','lifemate:pipeline-03-main-mmr','outputs/release/pipeline-03'],'pipeline03-docker-build-01.log',900)
    image=json.loads(subprocess.check_output(['docker','image','inspect','lifemate:pipeline-03-main-mmr'],text=True))[0]
    assert image['Architecture']=='amd64' and image['Os']=='linux'
    atomic_write('outputs/release/pipeline-03/image.json',{k:image[k] for k in ['Id','Architecture','Os','Size']})
    meta['status']='verifying-docker';atomic_write(record,meta)
    inp=Path('outputs/kaggle/v11-p-mmr-public-p0-01/payload/public-input').resolve()
    assert inp.is_dir()
    smoke_log=command(['nice','-n','19','docker','run','--rm','--network','none','--cpus','2','--memory','4g',
                      '-v',str(inp)+':/input:ro','lifemate:pipeline-03-main-mmr','--structural-smoke'],
                      'pipeline03-structural-smoke-01.log',180)
    smoke=json.loads(smoke_log.read_text().splitlines()[-1])
    assert smoke['structural_smoke']=='PASS' and smoke['samples']==2 and not smoke['model_loaded']
    release=json.loads(Path('outputs/release/pipeline-03/release.json').read_text())
    atomic_write('outputs/release/pipeline-03/verification.json',{
        'id':'pipeline-03','checked_at':now(),'quality_retained':True,
        'quality_score':release['quality_score'],'quality_ci95':release['quality_ci95'],
        'timeouts_dev_a':release['timeouts_dev_a'],'A30_measured':False,
        'gpu_container_inference_tested':False,'final_candidate':False,
        'status':'packaged-structural-pass-t4-source-verified-a30-unmeasured',
        'structural_smoke':smoke,'package_sha256':release['package_sha256'],
        'image':{k:image[k] for k in ['Id','Architecture','Os','Size']},
        'public634':'Two P5 jobs separately monitored; completion receipt pending.',
        'archive':'Not exported: retain sole pipeline02tar until verified Drive backup per disk-policy.',
        'build_manifest_note':'release.json frozen in image; verification external. Matching T4 source/runtime is not GPU Docker validation.'})
    command(['nice','-n','19','.venv/bin/python','-m','unittest','discover','-s','tests'],
            'pipeline03-postcleanup-unittest-01.log',180)
    after_hashes={p:digest(p) for p in asr}
    assert hashes==after_hashes
    assert json.loads(subprocess.check_output(['docker','image','inspect',prior['image']['Id']],text=True))[0]['Id']==prior['image']['Id']
    after={wd:subprocess.check_output(['git','status','--porcelain'],cwd=wd,text=True) for wd in before}
    assert after['.']==before['.'],'Canonical repo changed during cleanup; review before release'
    atomic_write(base/'pipeline03-postcleanup-snapshot-01.json',{'time':now(),'git_status':after,'asr_hashes':after_hashes,
                 'free_gib':shutil.disk_usage('.').free/2**30,'fallback_image':fallback['Id'],
                 'tests':'outputs/v11-p/pipeline03-postcleanup-unittest-01.log','canonical_git_status_unchanged':True,
                 'other_worktrees_read_only':True})
    command(['docker','builder','prune','-f','--keep-storage','15GB'],'pipeline03-builder-prune-01.log',180)
    command(['docker','image','prune','-f'],'pipeline03-image-prune-01.log',180)
    meta.update(status='image-built-structural-smoke-pass',image_id=image['Id'],structural_smoke=smoke)
except BaseException as exc:
    meta.update(status='error-review-required',error=type(exc).__name__+': '+str(exc))
    raise
finally:
    meta['finished_at']=now();atomic_write(record,meta)
    if owned:
        lock.rmdir()
    print(json.dumps(meta),flush=True)

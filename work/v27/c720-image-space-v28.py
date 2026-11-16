"""Plan or execute an explicitly approved deletion of two failed Docker images."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'work/v27/c720-image-space-v28'
TARGETS = {
    'lifemate:v27-s1b-real-code-f5c1646-wplall-e4': 'sha256:b5be4d93125f037c4781fb4684222e27a3cd1bf6fd907e1ba8588855bc12f817',
    'lifemate:v27-s3-vk2-staging-not-for-submission': 'sha256:86865bc6c4dc42f1a7c3da9e729efb9f207bd8c212dc9b64dabaf863072f2fcb',
}
RECLAIM = ['docker','run','--rm','--network','none','--privileged','--pid=host',
           'docker/desktop-reclaim-space@sha256:8b26e45c51632fd78131f3bddca76122bebc1dd8376f16dd26f769c7f33121fd']
def now():
    return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
def run(cmd):
    return subprocess.check_output(cmd,text=True,timeout=60)
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path):
    return json.loads(path.read_text())
def write(name,value):
    with (OUT/name).open('x') as f:
        json.dump(value,f,indent=2)
        f.write('\n')
def snapshot():
    ids=sorted(set(run(['docker','image','ls','-q','--no-trunc']).splitlines()))
    images=json.loads(run(['docker','image','inspect',*ids]))
    archives={}
    for p in (ROOT/'outputs/release').rglob('*.tar.gz'):
        s=p.stat()
        archives[str(p.relative_to(ROOT))]=[s.st_ino,s.st_size,s.st_mtime_ns]
    return {'time':now(),'images':{x['Id']:{k:x.get(k) for k in ('RepoTags','RootFS','Size')} for x in images},
            'archives':archives,'free_gib':shutil.disk_usage(ROOT).free/2**30}

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('mode',choices=['prepare','execute','check'])
args=parser.parse_args()
if args.mode=='prepare':
    OUT.mkdir()
    snap=snapshot()
    for tag,pin in TARGETS.items():
        assert json.loads(run(['docker','image','inspect',tag]))[0]['Id']==pin
        assert not run(['docker','ps','-aq','--filter','ancestor='+pin]).strip()
    write('plan.json',{'time':now(),'targets':TARGETS,
          'commands':[['docker','image','rm',tag] for tag in TARGETS]+[RECLAIM],
          'estimated_unique_bytes':45630000000,'approval_required':True,
          'conditions':['Build complete','No active Mac model/build/container','Exact explicit approval',
                        'Preserve all other images and all archives/source/weights/receipts'],
          'snapshot':snap,'no_prune':True,'no_file_deletion':True})
    print(json.dumps({'status':'PREPARED_NOT_AUTHORIZED','targets':TARGETS,'free_gib':snap['free_gib']}))
elif args.mode=='execute':
    plan=load(OUT/'plan.json')
    approval=load(OUT/'approval.json')
    assert approval['approved_targets']==TARGETS and approval['reclaim_already_free_blocks'] is True
    assert approval['plan_sha256']==sha(OUT/'plan.json') and approval['explicit_user_answer']
    build=ROOT/'outputs/release/v27-g1d-c720/final-build-v279'
    assert (build/'image.json').exists() or (
        (build/'disk-cancellation-v28.json').exists()
        and load(build/'disk-cancellation-v28.json')['build_terminal'] is True)
    assert not (ROOT/'outputs/handoff/mac-model.lockdir').exists()
    assert not run(['docker','ps','-q']).strip()
    assert not (OUT/'started.json').exists()
    for tag,pin in TARGETS.items():
        assert json.loads(run(['docker','image','inspect',tag]))[0]['Id']==pin
        assert not run(['docker','ps','-aq','--filter','ancestor='+pin]).strip()
    before=snapshot()
    write('before.json',before)
    lock=ROOT/'outputs/handoff/disk-cleanup.lockdir'
    lock.mkdir()
    try:
        write('started.json',{'time':now(),'pid':os.getpid(),'plan_sha256':sha(OUT/'plan.json'),'approval_sha256':sha(OUT/'approval.json')})
        with (OUT/'execution.log').open('x') as log:
            for command in plan['commands']:
                subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        after=snapshot()
        write('after.json',after)
        expected={k:v for k,v in before['images'].items() if k not in TARGETS.values()}
        assert after['images']==expected and after['archives']==before['archives']
        receipt={'time':now(),'status':'DONE','deleted_images':TARGETS,'archives_deleted':False,
                 'free_before_gib':before['free_gib'],'free_after_gib':after['free_gib'],
                 'freed_gib':after['free_gib']-before['free_gib'],'recovery':'Retained S1b/S3 contexts and model sources; no rebuild requested.'}
        write('images.DELETED.json',receipt)
        with (ROOT/'outputs/cleanup/ledger.jsonl').open('a') as f:
            f.write(json.dumps(receipt)+'\n')
        print(json.dumps(receipt))
    finally:
        lock.rmdir()
else:
    before,after=load(OUT/'before.json'),load(OUT/'after.json')
    live=snapshot()
    assert live['images']==after['images']=={k:v for k,v in before['images'].items() if k not in TARGETS.values()}
    assert live['archives']==after['archives']==before['archives']
    assert load(OUT/'images.DELETED.json')['status']=='DONE'
    write('check.json',{'time':now(),'verdict':'GO','separate_checker':True,
          'only_requested_images_removed':True,'all_archives_unchanged':True,
          'free_gib':live['free_gib'],'export_admitted':live['free_gib']>=95})
    print(json.dumps(load(OUT/'check.json')))

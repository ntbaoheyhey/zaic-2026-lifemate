"""CPU fixture check of two-parent preparation and idempotent shard identity."""
import base64
import contextlib
import copy
import hashlib
import io
import json
import os
import runpy
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

repo=Path.cwd()
sys.path[:0]=[str(repo/'scripts'),str(repo/'src'),str(repo/'work/v22')]
from lifemate.run_io import atomic_json
from v22_training import sha

main=runpy.run_path(str(repo/'work/v23a/prepare-a3-public.py'))['main']
globals_=main.__globals__
calls=[]

def prepared(root,plan_path,spec_path,code_root,metadata,out,index,asr_name,asr_kind,cap):
    spec=json.loads(spec_path.read_text())
    assert spec['job']=='fixture-f4'
    assert spec['soup']['second']['job']=='fixture-f4s'
    assert spec['soup']['coefficients']==[0.5,0.5]
    assert len(out.name+'-input')<=50
    out.mkdir(parents=True)
    (out/'kernel').mkdir()
    (out/'kernel/notebook.ipynb').write_text('{}')
    atomic_json(out/'plan.local.json',{'files':{'spec.json':base64.b64encode(spec_path.read_bytes()).decode()}})
    pre={'hard_wall_seconds':cap,'plan_sha256':sha(out/'plan.local.json'),'notebook_sha256':sha(out/'kernel/notebook.ipynb')}
    atomic_json(out/'preflight.json',pre)
    calls.append((out.name,index,copy.deepcopy(spec)))
    return pre

with tempfile.TemporaryDirectory(prefix='soup-preparation-fixture-') as tmp:
    os.chdir(tmp)
    try:
        bus=Path('outputs/handoff/v22');bus.mkdir(parents=True)
        Path('work/v23a').mkdir(parents=True)
        Path('work/v23a/select-a3-checkpoints.py').write_bytes((repo/'work/v23a/select-a3-checkpoints.py').read_bytes())
        Path('scripts').mkdir();Path('src').mkdir()
        Path('scripts/v23_soup.py').write_bytes((repo/'scripts/v23_soup.py').read_bytes())
        parents=[];claims=[]
        for arm,seen in [('F4',7200),('F4s',7800)]:
            job='fixture-'+arm.lower()
            launch=Path('outputs/kaggle')/job/'launch/plan.local.json'
            launch.parent.mkdir(parents=True)
            cfg={'job':job,'arm':{'datasets':{}},'evaluation_spec':{'base_sha256':{'config.json':'base-pin'},'controller':{},'alpha':1.0,'inference_transform':'untied-merge-cache-i10'}}
            atomic_json(launch,{'config':cfg,'packages':{'torch':'2.11.0'}})
            parent={'arm':arm,'job':job,'training_manifest':str(launch),'plan_sha256':sha(launch),'epoch_end_only':True}
            parents.append(parent)
            collected=launch.parent.parent/'collected'
            checkpoint=collected/f'fit/checkpoints/c{seen}'
            checkpoint.mkdir(parents=True)
            provenance={'base_pins':cfg['evaluation_spec']['base_sha256']}
            atomic_json(collected/'fit/input-provenance.json',provenance)
            atomic_json(checkpoint/'input-provenance.json',provenance)
            state={'epoch':1,'cursor':0,'sources_seen':seen,'fingerprint':'fixture'}
            atomic_json(checkpoint/'training.json',{'state':state,'epoch_end':True,'adapter_sha256':{'adapter_config.json':'config-pin','adapter_model.safetensors':'weight-pin'}})
            atomic_json(checkpoint/'resume-receipt.json',{'next_position':{k:state[k] for k in ('epoch','cursor','sources_seen')},'fingerprint':'fixture'})
            atomic_json(collected/'collection.json',{'job':job,'remote_status':'COMPLETE','weights_downloaded':False,'files_sha256':{str(p.relative_to(collected)):sha(p) for p in collected.rglob('*.json')}})
            claims.append({'job':job,'session':'V23A','status':'done'})
        atomic_json(bus/'v23A-A3-public-plan.json',{'soup':{'parent_jobs':parents},'eval_pool':['acc3','acc4']})
        atomic_json(Path('outputs/handoff/kaggle-claims.json'),{'claims':claims})
        metadata=b'{}\n';pin=hashlib.sha256(metadata).hexdigest()
        atomic_json(bus/'B2A.json',{'asr_final':{'name':'W-PL','epoch':4,'sha256':'a'*64}})
        asr={'name':'W-PL','kind':'whisper','pins':{'config.json':pin},'metadata':{'config.json':metadata},'source':{'kernel':'fixture/asr','version':1}}
        with patch.dict(globals_,{'resolve':lambda _record:asr,'prepare_job':prepared,'validate_plan':lambda p:None}),patch.object(sys,'argv',['prepare-a3-public.py','soup-F4-F4s']),contextlib.redirect_stdout(io.StringIO()):
            main()
            first=(bus/'v23A-A3-public-inputs.json').read_bytes()
            main()
            assert (bus/'v23A-A3-public-inputs.json').read_bytes()==first
        assert len(calls)==2 and [c[1] for c in calls]==[0,1]
        assert calls[0][2]==calls[1][2]
        result=json.loads(first)['arms'];assert len(result)==1
        record=next(iter(result.values()))
        assert record['soup_parent']['checkpoint']=='c7800'
        assert all(s['soup_parent']['job']=='fixture-f4s' for s in record['shards'])
    finally:
        os.chdir(repo)
print(json.dumps({'status':'PASS','two_parent_specs':True,'same_spec_both_shards':True,'idempotent_preparation':True,'dataset_slug_max':50,'gpu_jobs_launched':0,'fixture_only':True}))

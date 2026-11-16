"""Prepare each newly eligible candidate's first public measurement once."""
import base64,json,sys,tempfile,subprocess
from pathlib import Path
repo=Path.cwd();sys.path[:0]=[str(repo/'scripts'),str(repo/'src')]
from v208_prepare_public import freeze_source,prepare
from v208_public import prepare_reference
from v208_public_worker import validate_plan,sha,asr_metadata
root=Path('/Users/bao/Downloads/train+public_test')
for family in sys.argv[1:]:
 assert family in {'r1','c2'}
 measured=f'v21-{family}-selected-a152-01'
 work=repo/'work/v21'/f'{family}-public-a100'
 work.mkdir(exist_ok=True)
 source=work/'source';reference=work/'reference.json'
 evaluation=repo/'kaggle/jobs'/measured/'plan.local.json'
 collected=repo/'outputs/kaggle'/measured/'collected'
 quality=repo/'outputs/handoff/v20'/(measured+'-verdict/report.json')
 spec=collected/'g1-spec.json'
 assert not source.exists() and not reference.exists()
 freeze_source(evaluation,repo,source)
 prepare_reference(evaluation,collected,quality,source,reference)
 for i in (0,1):
  job=f'v21-{family}-public-p{i}-01';out=repo/'kaggle/jobs'/job
  pre=prepare(root,reference,spec,source,out,i)
  pre.update(worker_file='public-worker.py',arm=f'V21-{family.upper()}-PUBLIC',required_quota_hours=4)
  (out/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
  plan=json.loads((out/'plan.local.json').read_text());validate_plan(plan)
  assert plan['authorization']=='USER-APPROVED v21' and plan['training'] is False
  assert len(asr_metadata(plan))>0
  assert sha(out/'input/public-input.tar.gz')==plan['input_archive_sha256']
  with tempfile.TemporaryDirectory(prefix='public-import-',dir=repo/'work/v21') as tmp:
   stage=Path(tmp)
   for name,b64 in plan['files'].items():
    raw=base64.b64decode(b64)
    if name.endswith('.py'):
     compile(raw,name,'exec');p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
   subprocess.run([sys.executable,'-I','-c',"import sys;sys.path[:0]=[sys.argv[1]+'/scripts',sys.argv[1]+'/src'];import v208_public;assert v208_public.V21_POLICY=='v21-audio-public'",str(stage)],check=True)
  ready={'passed':True,'job':job,'samples':317,'alpha':1.0,'evaluation':measured,'A152':json.loads(quality.read_text())['panels']['A152']['score'],'plan_sha256':sha(out/'plan.local.json'),'source_contract':'exact measured inference snapshot','actual_staged_imports_pass':True,'asr_metadata_bound':True,'full_suite_reused':'work/v21/g3-lite-runtime-readiness.json','no_repeated_inference':True,'s2_disaster_pending':True}
  (out/'cpu-preflight.json').write_text(json.dumps(ready,indent=2)+'\n')
  print(json.dumps({'job':job,'ready':True,'samples':317,'A152':ready['A152'],'cap_hours':4}),flush=True)

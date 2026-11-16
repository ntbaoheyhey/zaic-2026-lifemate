"""Finish one public shard per process, retaining all previously prepared bytes."""
import base64,copy,json,sys,tarfile,tempfile,subprocess
from pathlib import Path
repo=Path.cwd();sys.path[:0]=[str(repo/'scripts'),str(repo/'src')]
from v208_prepare_public import freeze_source,prepare,seal
from v208_public import prepare_reference,require_reference
from v208_public_worker import validate_plan,sha,asr_metadata
family,index=sys.argv[1],int(sys.argv[2]);assert family in {'r1','c2'} and index in (0,1)
measured=f'v21-{family}-selected-a070-a152-01';job=f'v21-{family}-a070-public-p{index}-01';out=repo/'kaggle/jobs'/job
assert not (out/'cpu-preflight.json').exists(),'Already prepared; do not repeat'
work=repo/'work/v21'/f'{family}-public-a070';work.mkdir(exist_ok=True)
source=work/'source';reference=work/'reference.json';evaluation=repo/'kaggle/jobs'/measured/'plan.local.json';collected=repo/'outputs/kaggle'/measured/'collected';quality=repo/'outputs/handoff/v20'/(measured+'-verdict/report.json');spec=collected/'g1-spec.json'
if not source.exists():freeze_source(evaluation,repo,source)
if not reference.exists():prepare_reference(evaluation,collected,quality,source,reference)
require_reference(json.loads(reference.read_text()),spec,source)
if out.exists():
 assert family=='r1' and index==1 and set(p.name for p in out.iterdir())=={'public-input'}
 bundle=out/'public-input';original=repo/'kaggle/jobs/v21-i22-public-p1-r02/public-input/manifest.json'
 manifest=json.loads(original.read_text())
 files={str(p.relative_to(bundle)):sha(p) for p in bundle.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
 assert files==manifest['files_sha256'],'Prepared shard differs from retained official input'
 manifest.update(reference_sha256=sha(reference),spec_sha256=sha(spec))
 (bundle/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 archive=out/'input/public-input.tar.gz';archive.parent.mkdir()
 with tarfile.open(archive,'w:gz') as stream:
  for p in sorted(bundle.rglob('*')):
   if p.is_file() and '__pycache__' not in p.parts:stream.add(p,arcname=str(p.relative_to(bundle)),recursive=False)
 parent=repo/'kaggle/jobs/v21-r1-public-p0-01';plan=json.loads((parent/'plan.local.json').read_text())
 plan.update(job=job,index=1,input_archive_sha256=sha(archive),input_manifest_sha256=sha(bundle/'manifest.json'))
 pre=seal(plan,(parent/'input/public-worker.py').read_bytes(),out)
else:
 pre=prepare(Path('/Users/bao/Downloads/train+public_test'),reference,spec,source,out,index)
pre.update(worker_file='public-worker.py',arm=f'V21-{family.upper()}-A070-PUBLIC',required_quota_hours=4)
(out/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
plan=json.loads((out/'plan.local.json').read_text());validate_plan(plan)
assert plan['authorization']=='USER-APPROVED v21' and plan['training'] is False
assert len(asr_metadata(plan))>0 and sha(out/'input/public-input.tar.gz')==plan['input_archive_sha256']
with tempfile.TemporaryDirectory(prefix='public-import-',dir=repo/'work/v21') as tmp:
 stage=Path(tmp)
 for name,b64 in plan['files'].items():
  raw=base64.b64decode(b64)
  if name.endswith('.py'):
   compile(raw,name,'exec');p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
 subprocess.run([sys.executable,'-I','-c',"import sys;sys.path[:0]=[sys.argv[1]+'/scripts',sys.argv[1]+'/src'];import v208_public;assert v208_public.V21_POLICY=='v21-audio-public'",str(stage)],check=True)
ready={'passed':True,'job':job,'samples':317,'alpha':0.7,'evaluation':measured,'A152':json.loads(quality.read_text())['panels']['A152']['score'],'plan_sha256':sha(out/'plan.local.json'),'source_contract':'exact measured inference snapshot','actual_staged_imports_pass':True,'asr_metadata_bound':True,'full_suite_reused':'work/v21/g3-lite-runtime-readiness.json','no_repeated_inference':True,'s2_disaster_pending':True}
(out/'cpu-preflight.json').write_text(json.dumps(ready,indent=2)+'\n')
print(json.dumps({'job':job,'ready':True,'samples':317,'A152':ready['A152'],'cap_hours':4}),flush=True)

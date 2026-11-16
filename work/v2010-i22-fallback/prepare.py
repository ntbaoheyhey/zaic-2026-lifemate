"""Prepare the user's explicit public fallback with unchanged measured source."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime

repo=Path.cwd();code=repo/'.worktrees/train';out=repo/'work/v2010-i22-fallback'
sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from v208_prepare_public import freeze_source,prepare
from v208_public import prepare_reference,require_reference
from v18_gate_funnel import public_slice,s2_metrics
from lifemate.data import read_jsonl,tools_from_catalog
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
data=Path(os.environ['LIFEMATE_DATA_ROOT'])
quality=repo/'outputs/handoff/v20/i22-heldout-01-verdict/report.json'
collected=repo/'outputs/kaggle/v20-i22-heldout-01/collected'
source_plan=repo/'kaggle/jobs/v20-i22-heldout-01/plan.local.json'
spec=collected/'g1-spec.json'
assert load(quality)['status']=='I22_FAIL'
# Read-only label-free control, selected before new candidate inference.
ids=[r['id'] for r in read_jsonl(repo/'outputs/kaggle/v181-s2-best-160-01/results/predictions.jsonl')]
selection=load(repo/'outputs/kaggle/v181-s2-best-160-01/selection.json')
assert len(ids)==len(set(ids))==160
assert hashlib.sha256('\n'.join(sorted(ids)).encode()).hexdigest()==selection['selection_sha256']
public=read_jsonl(data/'public_test/public_test.jsonl')
assert sha(data/'public_test/public_test.jsonl')==selection['original_dataset_sha256']
apps=sorted({k.split('.')[0] for k in tools_from_catalog(data,'train') if '.' in k and k!='sys.ask_missing_info'})
assert set(public_slice(public,apps)['ids'])==set(ids)
validation=load(repo/'outputs/submissions/v18-w1-a035-01/validation.json')
preds=[];traces=[];pins={}
for evidence in validation['source_evidence']:
 folder=repo/'outputs/kaggle'/evidence['job']/'results-core/measurements/a035/public'
 for suffix,key in [('.jsonl','predictions_sha256'),('.traces.jsonl','traces_sha256'),('.run.json','run_sha256')]:
  path=folder/('predictions'+suffix);assert sha(path)==evidence[key];pins[str(path.relative_to(repo))]=sha(path)
 preds+=read_jsonl(folder/'predictions.jsonl');traces+=read_jsonl(folder/'predictions.traces.jsonl')
assert len(preds)==len(traces)==634
pick=lambda rows:[r for r in rows if r['id'] in set(ids)]
control=s2_metrics(pick(preds),pick(traces),pick(public),apps,ids)
control_report={'time':datetime.now().astimezone().isoformat(),'variant':'a035','frozen_ids':ids,'selection':selection,'metrics':control,'evidence_sha256':pins,'candidate_measured':False,'margins':{'empty':6,'timeouts':4,'schema_rejections':2,'execution_errors':0},'no_training_use':True}
p=out/'s2-control.json'
if p.exists():
 assert load(p)['metrics']==control and load(p)['evidence_sha256']==pins
else:p.write_text(json.dumps(control_report,indent=2)+'\n')
source=out/'source'
if not source.exists():freeze_source(source_plan,code,source)
reference=out/'reference.json'
if not reference.exists():prepare_reference(source_plan,collected,quality,source,reference,fallback_public=True)
require_reference(load(reference),spec,source)
reports=[]
for index in (0,1):
 job=repo/'kaggle/jobs'/f'v20-i22-public-p{index}'
 pre=load(job/'preflight.json') if job.exists() else prepare(data,reference,spec,source,job,index,cap=14400)
 pre.update(worker_file='public-worker.py',arm='I22-PUBLIC',required_quota_hours=4)
 (job/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
 plan=load(job/'plan.local.json')
 with tempfile.TemporaryDirectory() as tmp:
  stage=Path(tmp)
  for name,value in plan['files'].items():
   content=base64.b64decode(value,validate=True);assert hashlib.sha256(content).hexdigest()==plan['pins'][name]
   path=stage/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(content)
   if name.endswith('.py'):compile(content,name,'exec')
  env=dict(os.environ,PYTHONPATH=str(stage/'scripts')+os.pathsep+str(stage/'src'))
  command='from pathlib import Path;import json;from v208_public import require_reference;require_reference(json.loads(Path("reference.json").read_text()),Path("spec.json"),Path.cwd());from v20_g1_evaluate import G1AudioSample'
  result=subprocess.run([sys.executable,'-c',command],cwd=stage,env=env,capture_output=True,text=True,check=False)
  assert result.returncode==0,result.stderr
  worker=stage/'public-worker.py';worker.write_bytes((job/'input/public-worker.py').read_bytes())
  result=subprocess.run([sys.executable,'-I','-S','-c','import runpy,json,sys;runpy.run_path(sys.argv[1])["validate_plan"](json.loads(open(sys.argv[2]).read()))',str(worker),str(job/'plan.local.json')],cwd=stage,capture_output=True,text=True,check=False)
  assert result.returncode==0,result.stderr
 report={'passed':True,'job':job.name,'samples':317,'sealed_pins':len(plan['pins']),'source_identity_matches_measured':True,'isolated_fallback_and_worker_pass':True,'original_verdict':'I22_FAIL','training_stop_preserved':True,'g3_recipe_eligible':False,'s2_disaster_pending':True,'plan_sha256':sha(job/'plan.local.json')}
 (job/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n');reports.append(report)
(out/'cpu-readiness.json').write_text(json.dumps({'jobs':reports,'control':control,'reference_sha256':sha(reference)},indent=2)+'\n')
print(json.dumps({'prepared':[r['job'] for r in reports],'s2_control':control,'new_inference':False}))

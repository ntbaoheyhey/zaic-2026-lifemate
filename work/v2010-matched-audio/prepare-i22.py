"""Seal one new matched A152 gold run; reuse completed audio unchanged."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

repo=Path.cwd();code=repo/'.worktrees/train'
sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from v2010_audio_gold import prepare_rows,validate_rows
from v2010_g3 import checked_collection
from v208_prepare_g1_eval import seal
from v208_g1_eval_worker import evaluation_modes
from lifemate.data import read_jsonl
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
collected=repo/'outputs/kaggle/v20-i22-heldout-01/collected'
checked_collection(collected)
quality=load(repo/'outputs/handoff/v20/i22-heldout-01-verdict/report.json')
assert all(v['complete'] and v['execution_errors']==0 for v in quality['panels'].values())
source=repo/'kaggle/jobs/v20-i22-heldout-01/plan.local.json';parent=load(source)
output=repo/'kaggle/jobs/v20-i22-paired-gold-01';assert not output.exists()
files={k:base64.b64decode(v,validate=True) for k,v in parent['files'].items()}
assert all(hashlib.sha256(v).hexdigest()==parent['pins'][k] for k,v in files.items())
spec=load(collected/'g1-spec.json');assert files['spec.json']==(collected/'g1-spec.json').read_bytes()
audio=[json.loads(l) for l in files['g1-evaluation/audio.jsonl'].splitlines()]
raw={r['id']:r for r in read_jsonl(Path(os.environ['LIFEMATE_DATA_ROOT'])/'train/train.jsonl')}
rows,contract=prepare_rows(audio,raw,spec);validate_rows(rows,audio,spec,contract)
retained=load(repo/'work/v2010-matched-audio/cpu-readiness.json')
previous=next(c for c in retained['checks'] if c['job']=='v20-i22-heldout-01')
assert previous['native_message_parity'] and previous['contract']==contract
files['pairs/gold.jsonl']=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows).encode()
files['pairs/contract.json']=(json.dumps(contract,indent=2)+'\n').encode()
files['scripts/v2010_audio_gold.py']=(code/'scripts/v2010_audio_gold.py').read_bytes()
# All existing inference source remains byte-identical to measured I22.
assert all(files[k]==base64.b64decode(v) for k,v in parent['files'].items())
plan={k:parent[k] for k in ('model','packages','template_sha256')}
plan.update(job=output.name,parent_job=spec['job'],authorization='USER-APPROVED v20.10',
 training=False,paired_gold_only=True,evaluation_labels_uploaded=False,final_states_uploaded=False,
 promotion=False,g3_recipe_eligible=False,source_audio_job=parent['job'],
 source_audio_plan_sha256=sha(source),source_audio_collection_sha256=sha(collected/'collection.json'),
 source_audio_predictions_sha256=sha(collected/'A152.jsonl'),
 panels={'A152-gold':152},hard_wall_seconds=6300,
 files={k:base64.b64encode(v).decode() for k,v in files.items()},
 pins={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
assert evaluation_modes(plan,spec)==(('paired-gold','A152-gold'),)
worker=(code/'scripts/v208_g1_eval_worker.py').read_bytes()
pre=seal(plan,worker,output);pre.update(arm='I22-PAIRED-GOLD',worker_file='eval-worker.py',required_quota_hours=1.75)
(output/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
with tempfile.TemporaryDirectory() as tmp:
 stage=Path(tmp)
 for name,content in files.items():
  if name.startswith(('scripts/','src/','pairs/')):
   path=stage/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(content)
  if name.endswith('.py'):compile(content,name,'exec')
 worker_path=stage/'eval-worker.py';worker_path.write_bytes(worker)
 env=dict(os.environ,PYTHONPATH=str(stage/'scripts')+os.pathsep+str(stage/'src'))
 result=subprocess.run([sys.executable,'-c','from v2010_audio_gold import validate_rows;from v20_g1_evaluate import G1GoldSample'],cwd=stage,env=env,capture_output=True,text=True,check=False)
 assert result.returncode==0,result.stderr
 result=subprocess.run([sys.executable,'-I','-S','-c','import json,runpy,sys;runpy.run_path(sys.argv[1])["validate_plan"](json.loads(open(sys.argv[2]).read()))',str(worker_path),str(output/'plan.local.json')],cwd=stage,capture_output=True,text=True,check=False)
 assert result.returncode==0,result.stderr
report={'passed':True,'job':output.name,'samples':152,'pins':len(plan['pins']),'cap_hours':1.75,'source_audio_job':parent['job'],'source_spec_unchanged':True,'all_existing_inference_source_identical':True,'reuse_completed_native_parity':True,'isolated_worker_and_runtime_import':True,'no_audio_repetition':True,'no_training_or_gate_change':True}
(output/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n')
(repo/'work/v2010-matched-audio/i22-sealed-readiness.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))

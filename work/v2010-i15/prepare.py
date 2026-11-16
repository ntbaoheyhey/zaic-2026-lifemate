"""Prepare the preregistered retained-checkpoint inference after CPU parity."""
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

repo = Path.cwd()
code = repo / '.worktrees/train'
sys.path[:0] = [str(code/'scripts'), str(code/'src')]
from v2010_g3 import checked_collection
from v2010_i15 import selected_gold_ids
from v20_g1_evaluate import evaluation_rows
from v208_prepare_g1_eval import seal

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
output = repo/'kaggle/jobs/v20-i15-heldout-01'
assert not output.exists()
source_plan_path = repo/'kaggle/jobs/v20-i13-lr-b-01/plan.local.json'
source_plan = load(source_plan_path)
collected = repo/'outputs/kaggle/v20-i13-lr-b-01/collected'
collection = checked_collection(collected)
pilot = load(repo/'outputs/handoff/v20/i13-lr-b-01-verdict/report.json')
assert pilot['status']=='INCOMPLETE' and pilot['training_sources']==1546
assert pilot['plan_sha256']==sha(source_plan_path) and not pilot['full_fit_pilot_pass']
assert pilot['h50']['complete'] and pilot['h50']['execution_errors']==0
training = load(collected/'fit/training.json')
assert training['attempts']==1546 and training['updates']==1541
assert {'adapter_config.json','adapter_model.safetensors'}<=set(training['adapter_sha256'])
provenance=load(collected/'input-provenance.json')
assert provenance['plan_sha256']==sha(source_plan_path)
assert provenance['file_pins']==source_plan['pins']
parent_files={k:base64.b64decode(v,validate=True) for k,v in source_plan['files'].items()}
assert {k:hashlib.sha256(v).hexdigest() for k,v in parent_files.items()}==source_plan['pins']
cfg=json.loads(parent_files['bundle/config.json'])
evaluation=json.loads(parent_files['bundle/evaluation/config.json'])
ids=evaluation['panels']['h50']
bundle=repo/'outputs/handoff/v20/g1-evaluation-input-02'
manifest=load(bundle/'manifest.json')
fixed={r['id']:r for r in map(json.loads,(bundle/'gold.jsonl').read_text().splitlines())}
old={r['id']:r for r in map(json.loads,parent_files['bundle/evaluation/data/train/train.jsonl'].splitlines())}
assert all(old[sid]==fixed[sid] for sid in ids)
assert all(evaluation['initial_state_hashes'][sid]==manifest['initial_state_hashes'][sid] for sid in ids)
assert all(sha(code/name)==pin for name,pin in source_plan['pins'].items() if name.startswith('src/lifemate/'))
rows=list(map(json.loads,parent_files['bundle/messages.jsonl'].splitlines()))
held=set(manifest['panels']['H150']+manifest['panels']['A152'])
assert not any({row['id'],row.get('parent_id',row['id'])}&held for row in rows)
audio_plan=load(repo/'kaggle/jobs/v20-f1-a152-02/plan.local.json')
assert all(source_plan[k]==audio_plan[k] for k in ('model','packages','template_sha256'))
audio_spec=json.loads(base64.b64decode(audio_plan['files']['spec.json']))
assert cfg['controller']==audio_spec['controller']
spec={k:audio_spec[k] for k in ('controller','base_sha256','asr_sha256','asr_manifest_sha256','inference_transform')}
assert spec['base_sha256']==provenance['base_pins']
spec.update(job=source_plan['job'],diagnostic='I15-I13',adapter_directory='fit/adapter',checkpoint_record='fit/training.json',checkpoint_record_sha256=sha(collected/'fit/training.json'),adapter_sha256=training['adapter_sha256'],training_provenance_sha256=sha(collected/'input-provenance.json'),evaluation_manifest_sha256=sha(bundle/'manifest.json'),alpha=1.0,checkpoint_complete=False,skipped_steps=training['skipped_steps'],gold_reuse={'source_job':source_plan['job'],'ids':ids,'predictions_sha256':sha(collected/'probe/h50.jsonl'),'traces_sha256':sha(collected/'probe/h50.traces.jsonl'),'plan_sha256':sha(source_plan_path)})
new_ids=selected_gold_ids(spec,manifest['panels']['H150'])
assert len(new_ids)==100 and not set(new_ids)&set(ids)
for mode in ('gold','audio'):evaluation_rows(bundle,mode,spec)
files={name:base64.b64decode(value) for name,value in audio_plan['files'].items() if name.startswith(('scripts/','src/','asr/'))}
for name in ('v20_g1_evaluate.py','v208_g1_eval_worker.py','v2010_i15.py'):
 files['scripts/'+name]=(code/'scripts'/name).read_bytes()
files['spec.json']=(json.dumps(spec,indent=2)+'\n').encode()
for name,pin in manifest['files_sha256'].items():
 path=(bundle/name).resolve()
 assert path.is_relative_to(bundle.resolve()) and sha(path)==pin
 files['g1-evaluation/'+name]=path.read_bytes()
files['g1-evaluation/manifest.json']=(bundle/'manifest.json').read_bytes()
assert not any(name.endswith('messages.jsonl') for name in files)
with tempfile.TemporaryDirectory() as temporary:
 stage=Path(temporary)
 for name,data in files.items():
  if name.endswith('.py'):compile(data,name,'exec')
  if name.startswith(('scripts/','src/')):
   path=stage/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
 env=dict(os.environ,PYTHONPATH=str(stage/'scripts')+os.pathsep+str(stage/'src'))
 r=subprocess.run([sys.executable,'-c','from v20_g1_evaluate import G1AudioSample; from v208_g1_eval_worker import evaluation_modes; from v2010_i15 import selected_gold_ids'],cwd=stage,env=env,capture_output=True,text=True)
 assert r.returncode==0,r.stderr
plan={key:source_plan[key] for key in ('model','packages','template_sha256')}
plan.update(job=output.name,parent_job=source_plan['job'],authorization='USER-APPROVED v20.10',training=False,diagnostic='I15-I13',evaluation_labels_uploaded=False,final_states_uploaded=False,panels={'H150':100,'A152':152},hard_wall_seconds=10800,reused_gold_count=50,files={k:base64.b64encode(v).decode() for k,v in files.items()},pins={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
preflight=seal(plan,(code/'scripts/v208_g1_eval_worker.py').read_bytes(),output)
preflight.update(arm='I15',worker_file='eval-worker.py',required_quota_hours=3)
(output/'preflight.json').write_text(json.dumps(preflight,indent=2)+'\n')
report={'passed':True,'job':output.name,'new_gold_samples':100,'reused_gold_samples':50,'audio_samples':152,'cap_hours':3,'isolated_imports':True,'heldout_ancestry_overlap':0,'old_predictions_unchanged':True,'i13_verdict_unchanged':True,'g3_recipe_eligible':False,'pins':len(files)}
(output/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))

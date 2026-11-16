"""Seal the registered I22 snapshot evaluation without repeating its H20."""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zlib

repo = Path.cwd()
code = repo / '.worktrees/train'
sys.path[:0] = [str(code/'scripts'), str(code/'src')]
from v2010_i15 import selected_gold_ids, stopped_guard_contract
from v2010_g3 import checked_collection
from v20_g1_evaluate import evaluation_rows
from v208_prepare_g1_eval import seal
from v208_g1_eval_worker import evaluation_modes

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
digest = lambda b: hashlib.sha256(b).hexdigest()
output = repo/'kaggle/jobs/v20-i22-heldout-01'
assert not output.exists(), 'Reuse an existing preparation; never rebuild it'
source_path = repo/'kaggle/jobs/v20-i18-seg01/plan.local.json'
parent = load(source_path)
collected = repo/'outputs/kaggle/v20-i18-seg01/collected'
guard = repo/'outputs/handoff/v20/i18-seg01-verdict'
checked_collection(collected)
boundary = load(guard/'report.json')
assert boundary['guard_status']=='STOP' and not boundary['continuation_eligible']
assert boundary['sources_seen']==240 and not boundary['epoch_complete']
training=load(collected/'fit/training.json')
assert training['sources']==240 and training['updates']==60 and training['skipped_steps']==0
parent_files={k:base64.b64decode(v,validate=True) for k,v in parent['files'].items()}
assert {k:digest(v) for k,v in parent_files.items()}==parent['pins']
config=json.loads(parent_files['bundle/config.json'])
provenance=load(collected/'input-provenance.json')
bundle=repo/'outputs/handoff/v20/g1-evaluation-input-02'
manifest=load(bundle/'manifest.json')
rows=list(map(json.loads,parent_files['bundle/messages.jsonl'].splitlines()))
held=set(manifest['panels']['H150']+manifest['panels']['A152'])
assert not any({r['id'],r.get('parent_id',r['id'])}&held for r in rows)
assert not set(config['prefix_support']['seen_source_ids'])&held

audio_plan=load(repo/'kaggle/jobs/v20-f1-a152-02/plan.local.json')
assert all(parent[k]==audio_plan[k] for k in ('model','packages','template_sha256'))
audio_spec=json.loads(base64.b64decode(audio_plan['files']['spec.json']))
assert config['controller']==audio_spec['controller']
spec={k:audio_spec[k] for k in ('controller','base_sha256','asr_sha256','asr_manifest_sha256','inference_transform')}
assert spec['base_sha256']==provenance['base_pins']
spec.update(job=parent['job'],diagnostic='I22-I18',adapter_directory='fit/adapter',
 checkpoint_record='fit/training.json',checkpoint_record_sha256=sha(collected/'fit/training.json'),
 adapter_sha256=training['adapter_sha256'],training_provenance_sha256=sha(collected/'input-provenance.json'),
 evaluation_manifest_sha256=sha(bundle/'manifest.json'),alpha=1.0,checkpoint_complete=False,
 skipped_steps=0,training_guard_status='STOP',training_continuation_eligible=False)
spec['gold_reuse']=stopped_guard_contract(source_path,collected,guard,bundle,spec)
new_ids=selected_gold_ids(spec,manifest['panels']['H150'])
assert len(new_ids)==130 and not set(new_ids)&set(spec['gold_reuse']['ids'])
for mode in ('gold','audio'): evaluation_rows(bundle,mode,spec)

files={k:base64.b64decode(v,validate=True) for k,v in audio_plan['files'].items()
       if k.startswith(('scripts/','src/','asr/'))}
files.update({k:v for k,v in parent_files.items() if k.startswith(('scripts/','src/'))})
refresh=('v20_g1_evaluate.py','v208_g1_eval_worker.py','v2010_i15.py')
for name in refresh: files['scripts/'+name]=(code/'scripts'/name).read_bytes()
# The evaluator's math and controller classes are unchanged; only selection expands.
def functions(content):
 return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(content).body
         if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name!='main'}
assert functions(parent_files['scripts/v20_g1_evaluate.py'])==functions(files['scripts/v20_g1_evaluate.py'])
assert all(files[k]==v for k,v in parent_files.items() if k.startswith('src/'))
assert files['scripts/v20_g0_cuda.py']==parent_files['scripts/v20_g0_cuda.py']
files['spec.json']=(json.dumps(spec,indent=2)+'\n').encode()
for name,pin in manifest['files_sha256'].items():
 path=(bundle/name).resolve();assert path.is_relative_to(bundle.resolve()) and sha(path)==pin
 files['g1-evaluation/'+name]=path.read_bytes()
files['g1-evaluation/manifest.json']=(bundle/'manifest.json').read_bytes()
assert not any(name.endswith(('messages.jsonl','h20.jsonl')) or 'public_test' in name for name in files)
for name,data in files.items():
 assert not Path(name).is_absolute() and '..' not in Path(name).parts
 if name.endswith('.py'):compile(data,name,'exec')
 if name.endswith('train.jsonl') or name in ('g1-evaluation/gold.jsonl','g1-evaluation/audio.jsonl'):
  assert all(set(json.loads(line)) <= {'id','context','history','audio_text','audio','audio_path'} for line in data.splitlines())
with tempfile.TemporaryDirectory() as temporary:
 stage=Path(temporary)
 for name,data in files.items():
  if name.startswith(('scripts/','src/')):
   p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 env=dict(os.environ,PYTHONPATH=str(stage/'scripts')+os.pathsep+str(stage/'src'))
 r=subprocess.run([sys.executable,'-c','from v20_g1_evaluate import G1AudioSample, G1GoldSample; from v2010_i15 import selected_gold_ids'],cwd=stage,env=env,capture_output=True,text=True,check=False)
 assert r.returncode==0,r.stderr
plan={key:parent[key] for key in ('model','packages','template_sha256')}
plan.update(job=output.name,parent_job=parent['job'],authorization='USER-APPROVED v20.10',
 training=False,diagnostic='I22-I18',evaluation_labels_uploaded=False,final_states_uploaded=False,
 panels={'H150':130,'A152':152},hard_wall_seconds=9000,reused_gold_count=20,
 files={k:base64.b64encode(v).decode() for k,v in files.items()},pins={k:digest(v) for k,v in files.items()})
assert evaluation_modes(plan,spec)==(('gold','H150'),('audio','A152'))
pre=seal(plan,(code/'scripts/v208_g1_eval_worker.py').read_bytes(),output)
pre.update(arm='I22',worker_file='eval-worker.py',required_quota_hours=2.5)
(output/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
assert zlib.decompress((output/'input/eval-plan.zlib').read_bytes())==(output/'plan.local.json').read_bytes()
assert sha(output/'plan.local.json')==pre['plan_sha256']
assert sha(output/'input/eval-worker.py')==pre['worker_sha256']
assert sha(output/'kernel/notebook.ipynb')==pre['notebook_sha256']
report={'passed':True,'job':output.name,'pins':len(files),'retained_gold':20,'fresh_gold':130,
 'audio':152,'cap_hours':2.5,'training_guard_status':'STOP','training_continuation_eligible':False,
 'g3_recipe_eligible':False,'evaluation_functions_identical':True,'inference_source_identical':True,
 'isolated_imports':True,'heldout_ancestry_overlap':0,'no_training_or_inference_repeated':True,
 'source_changes':[k for k in parent_files if k.startswith(('scripts/','src/')) and files.get(k)!=parent_files[k]]}
(output/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))

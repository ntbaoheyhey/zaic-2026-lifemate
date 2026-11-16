import base64,hashlib,json,sys
from pathlib import Path
repo=Path.cwd();code=repo/'.worktrees/train';sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from v208_prepare import seal
from v208_merge_worker import probe_spec
from v2010_tool_transfer import validate_source,validate_inputs
load=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
e=load(repo/'work/v2010-tool-transfer/feasibility.json');assert e['status']=='PASS_CPU_ELIGIBILITY' and e['prompt_and_token_parity']==50
old=load(repo/'kaggle/jobs/v20-i19-demo-h50-01/plan.local.json')
files={k:base64.b64decode(v,validate=True) for k,v in old['files'].items()}
assert {k:hashlib.sha256(v).hexdigest() for k,v in files.items()}==old['pins']
for name in list(files):
 if name.startswith('bundle/fewshot/') or name=='bundle/train-membership.json':del files[name]
config=json.loads(files['bundle/config.json']);config.update(job='v20-i20-tool-h50-01',initiative='I20',fit_arm='I20',controller=config['control_controller'])
for key in ['bank_pins','control_controller']:config.pop(key)
files['bundle/config.json']=(json.dumps(config,indent=2)+'\n').encode()
for name in ['v208_merge_worker.py','v2010_tool_transfer.py','v20_model_download.py']:files['scripts/'+name]=(code/'scripts'/name).read_bytes()
plan={k:old[k] for k in ('model','template_sha256','packages','base_pins')}
plan.update(job=config['job'],phase='I20',initiative='I20',authorization=config['authorization'],training=False,hard_wall_seconds=3600,control_job='v20-i13-lr-b-01',adapter_source={'base_model':e['adapter_id'],'base_revision':e['adapter_revision']},adapter_sha256=e['adapter_sha256'],files={k:base64.b64encode(v).decode() for k,v in files.items()},pins={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
validate_source(plan);assert probe_spec(plan)==(3600,'v2010_tool_transfer.py')
evaluation=json.loads(files['bundle/evaluation/config.json']);rows=[json.loads(l) for l in files['bundle/evaluation/data/train/train.jsonl'].splitlines()];validate_inputs(config,evaluation,rows)
job=repo/'kaggle/jobs'/plan['job'];report=seal(plan,(code/'scripts/v208_merge_worker.py').read_bytes(),job)
report.update(training=False,baseline_inference_repeated=False,evaluation_samples=50,external_adapter=True)
(job/'preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['job','file_pins','evaluation_samples','hard_wall_seconds','external_adapter']}))

"""Seal only the existing H50 inputs and retained train-only MMR bank."""
import base64
import hashlib
import json
import sys
from pathlib import Path

repo=Path.cwd();code=repo/'.worktrees/train'
sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from p11_mmr_quota import MMRQuotaBank
from v2010_demo_probe import validate_inputs
from v2010_g3 import checked_collection
from v208_merge_worker import probe_spec
from v208_prepare import seal

load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
parent_path=repo/'kaggle/jobs/v20-i13-lr-b-01/plan.local.json'
parent=load(parent_path);collected=repo/'outputs/kaggle/v20-i13-lr-b-01/collected'
checked_collection(collected)
quality=load(repo/'outputs/handoff/v20/i13-lr-b-01-verdict/report.json')
assert quality['plan_sha256']==sha(parent_path) and quality['status']=='INCOMPLETE'
assert quality['h50']['complete'] and quality['h50']['execution_errors']==0
assert quality['training_sources']==1546 and quality['h50']['timeouts']==1
files={k:base64.b64decode(v,validate=True) for k,v in parent['files'].items()}
assert {k:hashlib.sha256(v).hexdigest() for k,v in files.items()}==parent['pins']
old=json.loads(files['bundle/config.json']);evaluation=json.loads(files['bundle/evaluation/config.json'])
ids=evaluation['panels']['h50'];visible={r['id']:r for r in map(json.loads,files['bundle/evaluation/data/train/train.jsonl'].splitlines())}
rows=[visible[sid] for sid in ids]
bank_dir=repo/'outputs/handoff/v18/w1-a035-release/package/data/fewshot'
bank=MMRQuotaBank(bank_dir,bank_dir.parent/'train-membership.json')
feasibility=load(repo/'work/v2010-demo-transfer/exact-feasibility.json')
assert all(feasibility['tokenizer_base_byte_parity'].values())
assert [r['id'] for r in feasibility['rows']]==ids and feasibility['bank_pins']==bank.pin
assert feasibility['heldout_ancestry_overlap']==0 and feasibility['max_prompt_tokens']+256<=16384
output=repo/'kaggle/jobs/v20-i19-demo-h50-01';assert not output.exists()
control_files=['kaggle/jobs/v20-i13-lr-b-01/plan.local.json','outputs/handoff/v20/i13-lr-b-01-verdict/report.json','outputs/handoff/v20/i13-lr-b-01-verdict/h50.json']
control_files+=['outputs/kaggle/v20-i13-lr-b-01/collected/'+n for n in ['probe/h50.jsonl','probe/h50.traces.jsonl','fit/training.json','input-provenance.json']]
cfg={'job':output.name,'initiative':'I19','fit_arm':'I19','authorization':'USER PRE-APPROVED v20.6','training':False,'controller':{**old['controller'],'fewshot_token_budget':2048},'control_controller':old['controller'],'excluded_ancestry':old['excluded_ancestry'],'sample_ids':ids,'source_ids':ids,'epochs':0,'learning_rate':0,'bank_pins':bank.pin,'control_file_pins':{name:sha(repo/name) for name in control_files}}
evaluation={'panels':{'h50':ids},'initial_state_hashes':{sid:evaluation['initial_state_hashes'][sid] for sid in ids}}
validate_inputs(cfg,evaluation,rows,bank)
kept={}
for name,content in files.items():
 if name.startswith(('scripts/','src/')) or name.startswith('bundle/evaluation/data/train/zaic_tools/') or name.endswith('train_tools_catalog.json'):
  kept[name]=content
 elif '/train_environment/' in name and name.split('/')[5] in ids:
  kept[name]=content
assert len([n for n in kept if '/train_environment/' in n])==50
for name in ['v208_merge_worker.py','v2010_demo_probe.py']:
 kept['scripts/'+name]=(code/'scripts'/name).read_bytes()
kept['bundle/config.json']=(json.dumps(cfg,indent=2)+'\n').encode()
kept['bundle/evaluation/config.json']=(json.dumps(evaluation,indent=2)+'\n').encode()
kept['bundle/evaluation/data/train/train.jsonl']=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows).encode()
for name in ['manifest.json','examples.jsonl']:
 kept['bundle/fewshot/'+name]=(bank_dir/name).read_bytes()
kept['bundle/train-membership.json']=(bank_dir.parent/'train-membership.json').read_bytes()
assert any('/zaic_tools/' in n for n in kept), 'Preserve the actual ToolEnv implementation'
training=load(collected/'fit/training.json');provenance=load(collected/'input-provenance.json')
assert provenance['plan_sha256']==sha(parent_path) and provenance['file_pins']==parent['pins']
plan={k:parent[k] for k in ['model','template_sha256','packages']}
plan.update(job=output.name,phase='I19',initiative='I19',authorization=cfg['authorization'],training=False,hard_wall_seconds=3600,parent_job=parent['job'],adapter_directory='fit/adapter',adapter_sha256=training['adapter_sha256'],base_pins=provenance['base_pins'],files={k:base64.b64encode(v).decode() for k,v in kept.items()},pins={k:hashlib.sha256(v).hexdigest() for k,v in kept.items()})
assert probe_spec(plan)==(3600,'v2010_demo_probe.py')
report=seal(plan,(code/'scripts/v208_merge_worker.py').read_bytes(),output)
report.update(training=False,baseline_inference_repeated=False,bank_rows=530,evaluation_samples=50)
(output/'preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['notebook_sha256','plan_sha256','worker_sha256','packed_sha256']}))

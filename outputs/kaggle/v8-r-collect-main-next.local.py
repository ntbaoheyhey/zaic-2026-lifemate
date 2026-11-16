import importlib.util,json,math,sys
from pathlib import Path
from autopilot_state import atomic_write,now,update_state
from kaggle_claims import edit_claims
from prepare_p2_llm_continuation import digest
job=sys.argv[1];assert job in ['v8-r-main-merge-fp16-02','v8-r-main-common48-01']
root=Path('outputs/kaggle')/job;s=json.loads(Path('outputs/train-state.json').read_text());j=next(x for x in s['kaggle_jobs'] if x['id']==job)
assert not s['user_paused'] and j['session']=='R' and j['status'] in ['COMPLETE','ERROR','CANCELLED']
if j.get('results_verified'):print(job,'already verified');raise SystemExit(0)
sp=importlib.util.spec_from_file_location('cli','outputs/kaggle/v72-b-onboard.local.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
meta=json.loads((root/'kernel/kernel-metadata.json').read_text());assert meta['is_private'] is True
pattern=r'(merged-llm-fp16/(run.json|download-manifest.json|config.json|generation_config.json|LICENSE)|heldout-result/(run.json|summary.json)|export.log|heldout.log)$'
r=m.cli(j['account'],['kernels','output',meta['id'],'-p',str(root/'results'),'--file-pattern',pattern,'--quiet'],root/'collect-next.local.log');assert r.returncode==0
folder='heldout-result' if 'common48' in job else 'merged-llm-fp16';result=root/'results'/folder
passed=False;summary={'id':job,'at':now(),'session':'R','platform':'kaggle','gpu':['Tesla T4','Tesla T4'],'dtype':'torch.float16','status':j['status'],'quality_measured':False}
if j['status']=='COMPLETE':
 run=json.loads((result/'run.json').read_text());assert run['platform']=='kaggle' and run['dtype']=='torch.float16'
 if folder=='merged-llm-fp16':
  spec=json.loads((root/'portable/export-code/export-input.json').read_text());source=json.loads(Path('outputs/kaggle/v7-b-main-resume-01/results/lora-epoch/run.json').read_text())
  manifest=json.loads((result/'download-manifest.json').read_text());registry=json.loads(Path('configs/models.json').read_text())
  assert run['status']=='export-complete' and manifest['conversion']==run and run['gpu']==['Tesla T4','Tesla T4']
  assert run['training_run_sha256']==spec['training_run_sha256'] and run['checkpoint_sha256']==spec['checkpoint_sha256'] and run['checkpoint']==spec['checkpoint']=='checkpoint-000200'
  assert run['base_parameters']==source['base_parameters']==run['saved_tensor_elements']<5000000000
  assert run['saved_tensor_elements']+registry['qwen3-asr']['base_parameter_count']<6000000000
  assert run['merged_layers_verified']==len(run['merged_layer_sha256'])==source['provenance']['config']['expected_modules']
  assert run['exporter_sha256']==digest(root/'portable/export-code/scripts/export_selected_llm_lora.py')
  assert run['versions']==json.loads(Path('outputs/kaggle/v8-r-main-merge-s1-01/results/merged-llm-fp16/run.json').read_text())['versions']
  for name in ['config.json','generation_config.json','LICENSE']:assert digest(result/name)==run['files_sha256'][name]
  assert 'Apache License' in (result/'LICENSE').read_text()
  summary.update(checkpoint=run['checkpoint'],training_run_sha256=run['training_run_sha256'],saved_tensor_elements=run['saved_tensor_elements'],combined_with_declared_asr=run['combined_with_declared_asr'],merged_layers_verified=run['merged_layers_verified'],metadata_consistent=True,weights_downloaded=False,exporter_sha256=run['exporter_sha256'])
 else:
  fast=json.loads(Path('outputs/kaggle/v7-b-llm-common-fast48-01/results/heldout-result/run.json').read_text())
  assert run['status']=='complete' and not run['smoke'] and run['examples']==48 and run['gpu_names']==['Tesla T4','Tesla T4']
  assert run['input_sha256']==digest(root/'portable/heldout-evaluation/run.json')
  for key in ['runtime','processed_tokens_sha256','examples','completion_tokens','gpu_names','dtype']:assert run[key]==fast[key],key
  assert run['results'][0]['checkpoint']=='checkpoint-000200' and math.isfinite(run['results'][0]['loss'])
  summary.update(partition='original-train-common-heldout',examples=48,completion_tokens=run['completion_tokens'],processed_tokens_sha256=run['processed_tokens_sha256'],main_loss=run['results'][0]['loss'],fast_loss=fast['results'][0]['loss'],comparable=True,quality_measured=False)
 summary['run_sha256']=digest(result/'run.json');passed=True
q=m.cli(j['account'],['quota','--format','json'],root/'quota-after.local.json');assert not q.returncode
remaining=float(next(x for x in json.loads(q.stdout) if x['resource']=='GPU')['remaining'].removesuffix('h'));used=round(j['gpu_hours_before']-remaining,2);stamp=now();summary.update(gpu_hours_actual=used,quota_hours_remaining=remaining,results_verified=passed)
with edit_claims() as doc:
 c=next(c for c in doc['claims'] if c['job']==job and c['session']=='R');assert c['status']=='running'
 c.update(status='done' if passed else 'failed',completed_at=stamp,gpu_hours_actual=used,quota_hours_remaining=remaining,note='Verified terminal metadata; no model weights downloaded; quality/submission stays with P.' if passed else 'Terminal failure; preserve all outputs before diagnosis.')
def change(state):
 entry=next(x for x in state['kaggle_jobs'] if x['id']==job);entry.update(results_verified=passed,results=str(result),verified_at=stamp,gpu_hours_actual=used,quota_hours_remaining=remaining,journaled=True)
 state['updated_at']=stamp
 return state
update_state('outputs/train-state.json',change)
f=Path('research/lifemate/experiments-train.jsonl');prior=[json.loads(x) for x in f.read_text().splitlines()];assert not any(x.get('id',x.get('run_id'))==job for x in prior)
with f.open('a') as h:h.write(json.dumps(summary,ensure_ascii=False)+'\n')
atomic_write(Path('research/lifemate')/(job+'-summary.json'),summary)
print(json.dumps(summary,ensure_ascii=False))

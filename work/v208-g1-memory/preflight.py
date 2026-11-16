"""Run the sealed notebook preflight, then verify the repair changes no data or recipe."""
import base64,json,sys
from pathlib import Path
sys.argv=['work/v208/preflight.py','kaggle/jobs/v20-g1-b-02']
exec(compile(Path('work/v208/preflight.py').read_text(),'existing-v208-preflight','exec'),{})
old=json.loads(Path('kaggle/jobs/v20-g1-b-01/plan.local.json').read_text())
new=json.loads(Path('kaggle/jobs/v20-g1-b-02/plan.local.json').read_text())
assert old['model']==new['model'] and old['packages']==new['packages']
assert old['hard_wall_seconds']==new['hard_wall_seconds']==43200
assert old['files'].keys()==new['files'].keys()
data=[k for k in old['files'] if not k.startswith(('scripts/','src/')) and k!='bundle/config.json']
assert all(old['pins'][k]==new['pins'][k] for k in data)
a=json.loads(base64.b64decode(old['files']['bundle/config.json']))
b=json.loads(base64.b64decode(new['files']['bundle/config.json']))
assert b.pop('lora_input_autocast') is True
assert b.pop('job')=='v20-g1-b-02';a.pop('job')
assert a==b
assert b['epoch_one_gate']['h150_minimum']==45
assert b['epoch_one_gate']['a152_execution_errors_maximum']==0
report={'same_frozen_data_files':len(data),'same_recipe_except_memory_execution':True,'original_attempt_seconds':43200,
 'new_attempt':2,'lora_input_autocast':True,'FP32_adapters_unchanged':True,'same_epoch_one_gate':True,'CUDA_fit_not_yet_measured':True}
Path('work/v208-g1-memory/sealed-repair-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))

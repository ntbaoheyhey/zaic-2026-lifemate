import json
import shutil
from pathlib import Path

from count_model_tensors import audit
from r11_asr_agent import visible_row
from r11_rationalize import digest
from render_fewshot_training import verify_paths
from lifemate.asr import audio_path, audio_references
from lifemate.data import load_runtime, read_jsonl
from lifemate.run_io import atomic_json, timestamp

directory = Path('outputs/v11-r6-agent-runtime-01')
plan_path = Path('outputs/v11-r6-agent-train16-plan-01.json')
assert not directory.exists() and not plan_path.exists()
source = Path('outputs/release/pipeline-03/package')
metadata = json.loads((source / 'package.json').read_text())
phase1_path = Path('outputs/v11-r6-asr-pair-train16-plan-02.json')
phase1 = json.loads(phase1_path.read_text())
verify_paths(phase1['input_sha256'])
names = [key for key in metadata['files_sha256'] if key.startswith('src/lifemate/') and key.endswith('.py')]
names += ['scripts/p11_mmr_quota.py','scripts/l10_dynamic_fewshot.py','scripts/submission_runtime.py']
source_hashes = {str(source / key):metadata['files_sha256'][key] for key in names}
verify_paths(source_hashes)
directory.mkdir()
for key in names:
    target = directory / key.removeprefix('src/')
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / key, target)
runtime_hashes = {str(p):digest(p) for p in sorted(directory.rglob('*.py'))}
rows = {r['id']:r for r in read_jsonl(Path('data/train/train.jsonl'))}
selected = [rows[sid] for sid in phase1['ids']]
runtime = load_runtime(Path('data'),'train')
initial = {}
inputs = {str(phase1_path):digest(phase1_path),str(source/'package.json'):digest(source/'package.json')}
for row in selected:
    state = Path('data/train/train_environment')/row['id']/'state.json'
    initial[row['id']] = runtime.state_hash(json.loads(state.read_text()))
    inputs[str(state)] = digest(state)
    for relative in audio_references(row):
        path = Path('data/train')/relative
        assert audio_path('data','train',relative).exists()
        inputs[str(path)] = digest(path)
for model in ['models/v10-d-main-4bit','models/v7-b-asr2-8bit-01']:
    for path in sorted(Path(model).iterdir()):
        if path.is_file():inputs[str(path)]=digest(path)
counts = [audit(Path(model)) for model in ['models/v10-d-main-4bit','models/v7-b-asr2-8bit-01']]
for path in ['scripts/r11_asr_agent.py','scripts/r11_asr_alternatives.py','tests/test_r11_asr_agent.py','outputs/v11-r6-run-agent-01.py','outputs/splits.json','outputs/p4-training-partition-01/manifest.json','outputs/v8-r-agent-heldout-150-01/manifest.json','data/train/train.jsonl','data/train/train_tools_catalog.json']:
    inputs[path] = digest(path)
for path in sorted(Path('data/train/zaic_tools').rglob('*.py')):
    inputs[str(path)] = digest(path)
inputs.update(runtime_hashes)
config = dict(metadata['config']);config.pop('context_limit')
settings = {'root':'data','split':'train','model':'models/v10-d-main-4bit','asr_model':'models/v7-b-asr2-8bit-01','fewshot_bank':'outputs/e5-fewshot-bank-v4-02','config':config,'initial_state_hashes':initial}
for name in ['manifest.json','examples.jsonl']:
    path=Path(settings['fewshot_bank'])/name
    inputs[str(path)]=digest(path)
record = {'time':timestamp(),'status':'prepared-conditional-not-launched','job':'v11-r6-agent-train16-01','ids':phase1['ids'],'settings':settings,'runtime_pythonpath':f'{directory}:{directory}/scripts:scripts','runtime_hashes':runtime_hashes,'input_sha256':inputs,'source_package':str(source),'source_package_sha256':digest(source/'package.json'),'model_tensor_audits':counts,'phase1_report':'outputs/v11-r6-asr-pair-train16-01/report.json','r5_decision':'outputs/v11-r5-pilot-agent-decision-01.json','arms':['control','alternative'],'watchdog_seconds':30,'supervisor_seconds':1800,'output':'outputs/v11-r6-agent-train16-01','gate':'positive paired agentdelta; no additional timeout,executionerror,falseempty; then heldout150 CIlo>0. No parameter/prompt/seed sweeps.','scope':'CPU preparation only; sampled evidence with retainedMMR,full live historyASR,oneToolEnv/sample/arm; no oracle text selection/fulltrain/BEST/submission'}
atomic_json(plan_path,record)
atomic_json(directory/'provenance.json',{'time':timestamp(),'source_package':str(source),'source_sha256':source_hashes,'files_sha256':runtime_hashes})
print(json.dumps({'plan':str(plan_path),'sources':len(names),'inputs':len(inputs),'samples':len(selected),'visible_row_keys':list(visible_row(selected[0]))}))

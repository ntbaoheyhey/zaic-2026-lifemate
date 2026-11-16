"""Freeze conditional full ASR heldout evaluation inputs without model loading."""
import copy
import json
from pathlib import Path

from lifemate.asr import audio_references
from lifemate.data import load_runtime, read_jsonl
from lifemate.run_io import atomic_json, timestamp
from r11_rationalize import digest
from render_fewshot_training import verify_paths

parent_path = Path('outputs/v11-r6-agent-train16-plan-01.json')
parent = json.loads(parent_path.read_text())
verify_paths(parent['input_sha256'])
manifest_path = Path('outputs/v8-r-agent-heldout-150-01/manifest.json')
manifest = json.loads(manifest_path.read_text())
ids = manifest['ids']
assert len(ids) == len(set(ids)) == 150
assert not set(ids) & set(parent['ids'])
raw_path = Path('data/train/train.jsonl')
raw = {r['id']: r for r in read_jsonl(raw_path)}
bank_path = Path(parent['settings']['fewshot_bank'])/'examples.jsonl'
bank_ids = {r['id'] for r in read_jsonl(bank_path)}
bank_audio = {a for sid in bank_ids for a in audio_references(raw[sid])}
heldout_audio = {a for sid in ids for a in audio_references(raw[sid])}
assert not set(ids) & bank_ids
assert not heldout_audio & bank_audio
runtime = load_runtime(Path('data'), 'train')
settings = copy.deepcopy(parent['settings'])
settings['initial_state_hashes'] = {}
inputs = dict(parent['input_sha256'])
for path in [parent_path, manifest_path, raw_path, bank_path, Path(__file__)]:
    inputs[str(path)] = digest(path)
for sid in ids:
    path = Path('data/train/train_environment')/sid/'state.json'
    inputs[str(path)] = digest(path)
    settings['initial_state_hashes'][sid] = runtime.state_hash(json.loads(path.read_text()))
for audio in sorted(heldout_audio):
    path = Path('data/train')/audio
    inputs[str(path)] = digest(path)
chunks=[]
offset=0
for index, size in enumerate([38,38,37,37]):
    chunks.append({'index':index,'job':f'v11-r6-agent-h150-part{index}-01','ids':ids[offset:offset+size],'arms':['control','alternative'],'supervisor_seconds':3500})
    offset += size
assert [sid for chunk in chunks for sid in chunk['ids']] == ids
out=Path('outputs/v11-r6-agent-heldout150-plan-01.json');assert not out.exists()
report={
    'time':timestamp(),'status':'conditional-inputs-prepared-no-runner-or-launch',
    'ids':ids,'settings':settings,'chunks':chunks,'runtime_pythonpath':parent['runtime_pythonpath'],
    'input_sha256':inputs,'prerequisites':{
        'R5':'complete-both-predetermined-checkpoints',
        'TRAIN16':'outputs/v11-r6-agent-train16-01/report.json must be complete, passes_gate true, exact parent plan SHA',
        'runner':'Prepare/review exact heldout runner and CPU2 before any launch; preserve actual calls and hard30s worker. No partial checkpoint/ASR selection.',
        'Mac':'shared mkdir lock, no cleanup lock, disk>=120GiB, user_paused=false; coordinate P before each chunk',
    },
    'frozen_gate':'All150 paired actual-agent scores complete, CI95lower>0 and positive delta; no timeout/executionerror/falseempty increase. Then P Kaggle confirmation only.',
    'selection':'Original150 heldout IDs in unchanged order, predetermined38/38/37/37 chunks; each chunk control then alternative, one model pair loaded; same main/MMR/asr/settings as TRAIN16.',
    'source_audio_audit':{'bank_sources':len(bank_ids),'heldout_sources':150,'source_overlap':0,'any_audio_overlap':0,'train16_source_overlap':0},
    'scope':'Preparation only; cannot launch if TRAIN16 gate fails. No tuning, new model, training, BEST or submission. Negative TRAIN16 result terminates this arm even though manifest is ready.',
}
atomic_json(out,report)
print(json.dumps({'status':report['status'],'samples':150,'chunks':[len(c['ids']) for c in chunks],'inputs':len(inputs),'audit':report['source_audio_audit']}))

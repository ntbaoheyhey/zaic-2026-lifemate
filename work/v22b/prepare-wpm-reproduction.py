"""Freeze the measured W-PM epoch4 training/export source, without tensors."""
import base64
import concurrent.futures
import datetime
import hashlib
import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from autopilot_state import locked
from lifemate.run_io import atomic_json
from v22_release_reproduction import hashes, relative, validate

bus = Path('outputs/handoff/v22')
root = bus / 'training-reproduction-B-wpm-epoch4'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert not root.exists(), 'Never overwrite an original source snapshot'
record = load(bus / 'asr-final-wpm-epoch4.json')
screen = Path('.worktrees/ship/kaggle/jobs/v22b-asr-whisper-small-01')
bundle = screen / 'bundle'
preflight = load(screen / 'preflight.json')
assert sha(bundle / 'v22-asr-root.json') == preflight['source_sha256']
assert sha(screen / 'kernel/notebook.ipynb') == preflight['notebook_sha256']
manifest = load(bundle / 'v22-asr-root.json')
original = Path('outputs/kaggle/v22b-asr-whisper-small-01/collected/asr-screen/W-PM')
best = load(original / 'best.json')
export_root = Path(record['metadata_path'])
export = load(export_root / 'export.json')
assert sha(original / 'best.json') == export['source_best_sha256']
assert record['files_sha256'] == export['files_sha256']
assert best['epoch'] == 4 and best['train_clips'] == 4502 and best['dev_clips'] == 534
metadata = load('work/v22b/W-PM-source-files.json')
assert metadata['sha'] == record['revision']
base_pins = {s['rfilename']: s['lfs']['sha256'] for s in metadata['siblings'] if s.get('lfs')}

def small_pin(item):
    name = item['rfilename']
    assert item['size'] < 4_000_000
    url = 'https://huggingface.co/' + record['repo'] + '/resolve/' + record['revision'] + '/' + name
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = response.read(4_000_001)
    assert len(payload) == item['size']
    return name, hashlib.sha256(payload).hexdigest()

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    base_pins.update(pool.map(small_pin, [s for s in metadata['siblings'] if not s.get('lfs')]))
root.mkdir()
base_resource = {
    'url': 'https://huggingface.co/' + record['repo'] + '/tree/' + record['revision'],
    'revision': record['revision'], 'files_sha256': base_pins,
    'instructions': 'Download the exact upstream revision. Original trainer uses this pinned revision; verify tensor LFS SHA256 and processor/config bytes. Base weights remain remote.',
}

def copy(stage, source, name):
    relative(name)
    target = root / 'stages' / stage['id'] / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    stage['source_files_sha256'][name] = sha(target)

notebook = load(screen / 'kernel/notebook.ipynb')
notebook_code = '\n'.join(''.join(c['source']) for c in notebook['cells'] if c['cell_type'] == 'code')
packages = dict(re.findall(r"'([a-zA-Z0-9_-]+)==([^']+)'", notebook_code))
dataset = load(screen / 'kernel/kernel-metadata.json')['dataset_sources'][0]
stage = {
    'id': 'v22b-wpm-epoch4-training', 'component': 'asr', 'seed': 2026,
    'description': 'Original W-PM full encoder+decoder training on4502 train clips;534 source-isolated dev clips. Original eight-epoch schedule and three-hour notebook cap retained epoch4 as best (CER6.6301%). Historical companion W-T is part of the unchanged original notebook replay; no new run is performed.',
    'depends_on': [], 'source_files_sha256': {},
    'output_files_sha256': {'asr-screen/W-PM/best/' + k: v for k, v in export['checkpoint_sha256'].items()},
    'commands': [['python', '-c', "import json,os; n=json.load(open('notebook.ipynb')); os.chdir('/kaggle/working'); exec(''.join(''.join(c['source']) for c in n['cells'] if c['cell_type']=='code'))"]],
    'environment': {}, 'packages': packages,
    'resources': [
        {'url': 'https://www.kaggle.com/datasets/' + dataset + '/versions/1',
         'revision': '1', 'files_sha256': {'v22-asr-root.json': preflight['source_sha256'], **manifest['files_sha256']},
         'instructions': 'Mount the original private input in a fresh T4x2 notebook. The archive may be expanded by Kaggle; the unchanged notebook locates v22-asr-root.json by SHA256 and verifies all source, train audio and ASR transcript files. No public/private-test audio belongs to this training input.'}, base_resource],
    'runtime_argv_evidence': 'Original notebook and candidate_command construct the exact invocation. Identity receipt records actual max_seconds=10215.004235312; elapsed-dependent deadline argv is preserved as recorded, not claimed portable across hardware.',
    'selection': 'Retain original epoch4 checkpoint and best.json with the output hashes below. The original screen did not save optimizer/scheduler/RNG; it is not an exact-resume source.',
}
stage['output_files_sha256']['asr-screen/W-PM/best.json'] = sha(original / 'best.json')
for name, expected in manifest['files_sha256'].items():
    if name.startswith(('scripts/', 'src/')) or name == 'pins.json':
        assert sha(bundle / name) == expected
        copy(stage, bundle / name, 'payload/' + name)
copy(stage, bundle / 'v22-asr-root.json', 'payload/v22-asr-root.json')
copy(stage, screen / 'kernel/notebook.ipynb', 'notebook.ipynb')
for name in ['best.json', 'identity.json', 'metrics.jsonl', 'budget-stop.json']:
    # JSONL metrics are transformed into a JSON evidence array; original bytes
    # remain in the collected run and their hash is recorded separately.
    if name.endswith('.jsonl'):
        stage['metrics_original_sha256'] = sha(original / name)
        continue
    copy(stage, original / name, 'evidence/' + name)
stages = [stage]

pair = Path('.worktrees/ship/kaggle/jobs/v22b-asr-pair-01')
plan = load(pair / 'plan.local.json')
pair_preflight = load(pair / 'preflight.json')
assert sha(pair / 'plan.local.json') == pair_preflight['plan_sha256']
assert sha(pair / 'input/v22-worker.py') == pair_preflight['worker_sha256']
stage = {
    'id': 'v22b-wpm-epoch4-fp16-export', 'component': 'asr', 'seed': 2026,
    'description': 'Original pre-evaluation FP16 export measured in paired A152 and public45.98. No additional fine-tuning; config and processor normalization come from the original exporter.',
    'depends_on': [stages[0]['id']], 'source_files_sha256': {},
    'output_files_sha256': {'asr-eval/W-PM/' + k: v for k, v in export['files_sha256'].items()},
    'commands': [['python', '-c', "import json; from v22_asr_eval_export import export_for_eval; export_for_eval('asr-screen/W-PM/best',json.load(open('evidence/selected.json')),'asr-eval/W-PM')"]],
    'environment': {'PYTHONPATH': 'payload/scripts:payload/src', 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'},
    'packages': plan['packages'], 'resources': [],
    'setup_instructions': 'Place the preceding stage asr-screen/W-PM directory, including best.json and best/, beside this stage. Install the recorded package versions, then run the original export function; compare every output hash. No inference evaluation labels or audio are embedded.',
    'runtime_argv_evidence': 'Portable invocation of the exact export_for_eval function executed before original B3 candidate evaluation. Original pair worker source and export receipt bind the checkpoint and output bytes.',
}
for name, encoded in plan['files'].items():
    if name.startswith(('scripts/', 'src/')):
        payload = base64.b64decode(encoded, validate=True)
        assert hashlib.sha256(payload).hexdigest() == plan['pins'][name]
        target = root / 'stages' / stage['id'] / 'payload' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        stage['source_files_sha256']['payload/' + name] = sha(target)
selected = root / 'stages' / stage['id'] / 'evidence/selected.json'
atomic_json(selected, plan['asr_candidate'])
stage['source_files_sha256']['evidence/selected.json'] = sha(selected)
copy(stage, pair / 'input/v22-worker.py', 'original-pair-worker.py')
copy(stage, export_root / 'export.json', 'evidence/export.json')
for name, expected in export['files_sha256'].items():
    if not name.endswith('.safetensors'):
        assert sha(export_root / name) == expected
        copy(stage, export_root / name, 'inference-metadata/' + name)
stages.append(stage)
for stage in stages:
    hashes(stage['source_files_sha256']); hashes(stage['output_files_sha256'])
    for name, expected in stage['source_files_sha256'].items():
        assert sha(root / 'stages' / stage['id'] / name) == expected
sealed = load('outputs/release/v22-solution1/context/training_code/reproduction.json')
config = load(bus / 'solution2-build.json')
combined = {**sealed, 'stages': [s for s in sealed['stages'] if s['component'] != 'asr'] + stages,
            'inference_files_sha256': {k: v['files_sha256'] for k, v in config['models'].items()}}
validate(combined, {'models': config['models']})
fragment = {
    'format': 'v22-asr-reproduction-fragment', 'status': 'ORIGINAL_SOURCE_AND_RESOURCE_PINS_VERIFIED',
    'time': datetime.datetime.now().astimezone().isoformat(), 'asr': 'W-PM', 'epoch': 4,
    'public_score': 45.98, 'training_data_policy': 'train-only',
    'inference_files_sha256': export['files_sha256'], 'stages': stages,
    'weights_downloaded': False, 'raw_training_rows_embedded': False,
    'source_bytes': sum(p.stat().st_size for p in (root / 'stages').rglob('*') if p.is_file()),
    'note': 'Matches selected epoch4 export. Final LLM stage binding, CUDA parity, CPU smoke and full archive remain in the Solution2 build; sealed Solution1 is untouched.',
}
atomic_json(root / 'asr-fragment.json', fragment)
with locked(bus / 'B2A.json'):
    data = load(bus / 'B2A.json')
    data['v22_3']['solution2_build']['asr_reproduction'] = {
        'status': fragment['status'], 'manifest': str(root / 'asr-fragment.json'),
        'sha256': sha(root / 'asr-fragment.json'), 'source_bytes': fragment['source_bytes'],
        'stages': [s['id'] for s in stages], 'combined_manifest_validation': 'PASS',
        'weights_downloaded': False, 'raw_training_rows_embedded': False}
    atomic_json(bus / 'B2A.json', data)
print(json.dumps({'status': fragment['status'], 'source_bytes': fragment['source_bytes'],
                  'stages': len(stages), 'combined_manifest_validation': 'PASS'}))

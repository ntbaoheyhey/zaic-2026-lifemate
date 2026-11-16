"""Stage exact c720 training ancestry; export and content review remain required."""
import base64
import copy
import hashlib
import json
import shutil
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
old = root / 'outputs/release/v27-s3/g1d-dossier-checked-v278'
out = root / 'outputs/release/v27-g1d-c720/training-dossier-v279'
assert not out.exists() and shutil.disk_usage(root).free / 2**30 >= 80.2
review_path = root / 'outputs/handoff/v22/C/v27C-G1d-dossier.json'
review = load(review_path)
assert review['verdict'] == 'GO' and review['manifest_sha256'] == sha(old / 'manifest.json')
assert review['descriptor_sha256'] == sha(old / 'reproduction.json')
for name, pin in load(old / 'manifest.json')['files_sha256'].items():
    assert sha(old / name) == pin
prior = load(old / 'reproduction.json')
stages = copy.deepcopy(prior['stages'][:-1])
assert prior['stages'][-1]['id'] == 'v27b-g1d-first-merge-01' and len(stages) == 12
job = 'v26a-g1d-final-01'
jr = root / 'outputs/kaggle' / job
plan = load(jr / 'launch/plan.local.json')
col = load(jr / 'collected/collection.json')
preflight = load(jr / 'launch/cpu-preflight.json')
runtime = load(jr / 'collected/fit/input-provenance.json')
cp = jr / 'collected/fit/checkpoints/c00000720'
training = load(cp / 'training.json')
resume = load(cp / 'resume-receipt.json')
assert col['job'] == job and col['remote_status'] == 'COMPLETE' and col['notebook_version'] == 1
assert plan['resume']['parent_job'] == stages[-1]['id'] == 'v26a-g1d-pilot-03'
assert plan['resume']['next_position']['sources_seen'] == 360
parent = root / 'outputs/kaggle/v26a-g1d-pilot-03/collected/fit/checkpoints/c00000360/resume-receipt.json'
assert sha(parent) == plan['resume']['receipt_sha256']
assert load(parent)['next_position'] == plan['resume']['next_position']
assert runtime['file_pins'] == plan['pins'] and runtime['pool_pins'] == plan['config']['pool_pins']
assert not runtime['evaluation_labels_uploaded'] and not runtime['final_states_uploaded']
assert training['state']['sources_seen'] == 720 and training['state']['skips'] == 0
assert resume['fingerprint'] == training['state']['fingerprint']
assert all(resume['files_sha256']['adapter/' + n] == pin for n, pin in training['adapter_sha256'].items())
spec = load(root / 'outputs/release/v27-g1d-c720/source-preparation-v279/source/release.json')
assert spec['checkpoint_spec_sha256'] == load(root / 'outputs/handoff/v22/C/v27C-c720-intake-v279.json')['spec_sha256']
raw_plan = zlib.decompress((jr / 'launch/input/v22-plan.zlib').read_bytes())
assert json.loads(raw_plan) == plan and hashlib.sha256(raw_plan).hexdigest() == preflight['plan_sha256']
for name, key in [('notebook.ipynb', 'notebook_sha256'), ('v22-worker.py', 'worker_sha256')]:
    path = jr / ('launch/kernel' if name.endswith('ipynb') else 'launch/input') / name
    assert sha(path) == preflight[key]
for name in ('v22-worker.py', 'v22-plan.zlib'):
    assert (jr / 'launch/input' / name).read_bytes() == (jr / 'launch/input-read' / name).read_bytes()
encoded = dict(plan['files'])
assets = {}
for item in plan['external_assets']:
    path = jr / 'shared-assets' / item['name']
    assert sha(path) == item['sha256']
    entries = json.loads(zlib.decompress(path.read_bytes()))
    assert not set(entries) & set(encoded)
    encoded.update(entries)
    assets[item['name']] = item['sha256']
expanded = {n: hashlib.sha256(base64.b64decode(v, validate=True)).hexdigest() for n, v in encoded.items()}
assert expanded == plan['pins'] and len(expanded) == 1334
meta_path = out.parent / 'training-resources-v279.json'
meta = load(meta_path)
assert meta['job'] == job and meta['observing_account'] == 'acc4'
assert meta['kernel']['isPrivate'] and meta['kernel']['currentVersionNumber'] == 1
resources = []
for item in meta['resources']:
    kind, ref, detail = item['kind'], item['ref'], item['metadata']
    assert detail['isPrivate'] and detail['currentVersionNumber'] == 1
    if kind == 'datasets':
        assert [v['versionNumber'] for v in detail['versions']] == [1]
        if ref.endswith(job + '-input'):
            assert load(jr / 'launch/dataset-attempt.json')['ref'] == ref
            pins = {**assets, **{n: sha(jr / 'launch/input' / n) for n in ('v22-plan.zlib', 'v22-worker.py')}}
        else:
            assert ref.endswith('zaic26-wpl-all-inference-v23b')
            pins = plan['init_spec']['asr_sha256']
    elif ref.endswith(plan['resume']['parent_job']):
        pins = {**{'fit/checkpoints/c00000360/' + n: p for n, p in load(parent)['files_sha256'].items()},
                'fit/checkpoints/c00000360/resume-receipt.json': sha(parent)}
    else:
        assert kind == 'kernels' and ref.endswith(plan['init_spec']['job'])
        init = plan['init_spec']
        pins = {'fit/' + init['adapter_directory'] + '/' + n: p for n, p in init['adapter_sha256'].items()}
        pins['fit/' + init['checkpoint_record']] = init['checkpoint_record_sha256']
        pins['fit/input-provenance.json'] = init['training_provenance_sha256']
    resources.append({'url': 'https://www.kaggle.com/' + ('datasets/' if kind == 'datasets' else 'code/') + ref + ('/versions/1' if kind == 'datasets' else ''),
                      'revision': '1', 'files_sha256': pins,
                      'instructions': 'Mount the original private version1 resource; verify each selected hash before executing the retained notebook.'})
resources.append({'url': 'https://huggingface.co/' + plan['model']['base_model'] + '/tree/' + plan['model']['base_revision'],
                  'revision': plan['model']['base_revision'], 'files_sha256': runtime['base_pins'],
                  'instructions': 'Use this exact upstream FP16 base revision with the retained continuation and alpha1 inference export.'})
out.mkdir()
def put(name, raw):
    path = out / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return sha(path)
for stage in stages:
    for name, pin in stage['source_files_sha256'].items():
        relative = 'stages/' + stage['id'] + '/' + name
        assert put(relative, (old / relative).read_bytes()) == pin
shutil.copytree(old / 'receipts', out / 'receipts')
sources = {}
for name, value in encoded.items():
    if name.startswith(('src/', 'scripts/')) and name.endswith('.py'):
        assert '..' not in Path(name).parts and not Path(name).is_absolute()
        sources[name] = put('stages/' + job + '/' + name, base64.b64decode(value, validate=True))
for name, raw in [('v22-plan.json', raw_plan), ('notebook.ipynb', (jr / 'launch/kernel/notebook.ipynb').read_bytes()),
                  ('v22-worker.py', (jr / 'launch/input/v22-worker.py').read_bytes()),
                  ('input-provenance.json', (jr / 'collected/fit/input-provenance.json').read_bytes())]:
    sources[name] = put('stages/' + job + '/' + name, raw)
receipts = {}
for name in ('training.json', 'resume-receipt.json', 'input-provenance.json'):
    path = cp / name
    assert sha(path) == col['files_sha256']['fit/checkpoints/c00000720/' + name]
    receipts[name] = put('receipts/' + job + '/' + name, path.read_bytes())
put('receipts/' + job + '/remote-resources.json', meta_path.read_bytes())
put('receipts/' + job + '/collection.json', (jr / 'collected/collection.json').read_bytes())
stage = {'id': job, 'component': 'llm', 'depends_on': ['v26a-g1d-pilot-03'],
         'seed': plan['config']['arm']['seed'], 'description': 'Exact executed G1d final continuation from c360; select retained c720 from the completed2600-source run.',
         'selected_checkpoint': 'c00000720', 'source_files_sha256': sources,
         'output_files_sha256': {**{'fit/checkpoints/c00000720/' + n: p for n, p in resume['files_sha256'].items()},
                                 'fit/checkpoints/c00000720/resume-receipt.json': sha(cp / 'resume-receipt.json')},
         'selected_state': training['state'], 'receipts_sha256': receipts,
         'original_plan_sha256': preflight['plan_sha256'], 'original_notebook_sha256': preflight['notebook_sha256'],
         'packages': plan['packages'], 'training_config': plan['config']['arm'], 'external_assets': plan['external_assets'],
         'resources': resources, 'resource_membership_status': 'EXACT_LOCAL_AND_EXECUTED_MEMBERSHIP_WITH_SINGLE_REMOTE_VERSION',
         'source_availability': 'included_and_byte_verified', 'environment': {},
         'commands': [['python', '-m', 'jupyter', 'nbconvert', '--to', 'notebook', '--execute', 'notebook.ipynb']],
         'working_directory_requirement': 'Original Kaggle input mounts; training data and weights remain external.'}
draft = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
         'status': 'C720_TRAINING_ANCESTRY_STAGED_EXPORT_AND_CONTENT_REVIEW_REQUIRED',
         'complete_attachable': False, 'training_data_policy': 'train-only', 'stages': stages + [stage],
         'inherited_descriptor_sha256': sha(old / 'reproduction.json'), 'inherited_checker_sha256': sha(review_path),
         'input_files_verified': len(expanded), 'training_rerun': False, 'model_weights_embedded': False,
         'raw_training_data_embedded': False, 'public_environment_files_read': False,
         'pending': ['Actual c720 export stage and output hash maps', 'Independent complete source/content review', 'Final reproduction schema and attachment verification']}
put('draft.json', (json.dumps(draft, indent=2) + '\n').encode())
index = {str(p.relative_to(out)): sha(p) for p in sorted(out.rglob('*')) if p.is_file()}
put('manifest.json', (json.dumps({'files_sha256': index}, indent=2) + '\n').encode())
print(json.dumps({'status': draft['status'], 'stages': len(draft['stages']), 'new_source_files': len(sources),
                  'input_pins': len(expanded), 'complete_attachable': False}))

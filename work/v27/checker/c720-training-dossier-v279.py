"""Independently rederive the staged c720 training ancestry from executed inputs."""
import base64
import hashlib
import json
import re
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
out = root / 'outputs/release/v27-g1d-c720/training-dossier-v279'
prior = root / 'outputs/release/v27-s3/g1d-dossier-checked-v278'
target = root / 'outputs/handoff/v22/C/v27C-c720-training-dossier-v279.json'
assert not target.exists()
draft = load(out / 'draft.json')
assert not draft['complete_attachable'] and not draft['model_weights_embedded']
assert not draft['raw_training_data_embedded'] and not draft['training_rerun']
assert len(draft['stages']) == 13
previous = load(prior / 'reproduction.json')
old_review = load(root / 'outputs/handoff/v22/C/v27C-G1d-dossier.json')
assert old_review['verdict'] == 'GO' and old_review['descriptor_sha256'] == sha(prior / 'reproduction.json')
assert draft['inherited_descriptor_sha256'] == old_review['descriptor_sha256']
assert draft['stages'][:-1] == previous['stages'][:-1]
coverage = {}
for stage in draft['stages']:
    for name, pin in stage['source_files_sha256'].items():
        rel = 'stages/' + stage['id'] + '/' + name
        path = out / rel
        assert path.is_file() and not path.is_symlink() and sha(path) == pin
        coverage[rel] = pin
        if stage['id'] != 'v26a-g1d-final-01':
            assert sha(prior / rel) == pin
stage = draft['stages'][-1]
assert stage['id'] == 'v26a-g1d-final-01'
assert stage['depends_on'] == ['v26a-g1d-pilot-03'] and stage['selected_checkpoint'] == 'c00000720'
jr = root / 'outputs/kaggle/v26a-g1d-final-01'
col = load(jr / 'collected/collection.json')
assert col['remote_status'] == 'COMPLETE' and col['notebook_version'] == 1
cp = jr / 'collected/fit/checkpoints/c00000720'
for name in ('training.json', 'resume-receipt.json', 'input-provenance.json'):
    pin = sha(cp / name)
    assert pin == col['files_sha256']['fit/checkpoints/c00000720/' + name]
    assert pin == sha(out / 'receipts' / stage['id'] / name) == stage['receipts_sha256'][name]
training, resume = load(cp / 'training.json'), load(cp / 'resume-receipt.json')
spec = load(root / '.worktrees/lb/work/v27lb/exports/v27lb-g1d-c720-merge-01/plan.local.json')['spec']
assert training['adapter_sha256'] == spec['adapter_sha256']
assert spec['checkpoint_record_sha256'] == sha(cp / 'training.json')
assert spec['training_provenance_sha256'] == sha(cp / 'input-provenance.json')
assert stage['selected_state'] == training['state'] and training['state']['sources_seen'] == 720
assert training['state']['updates'] == 180 and training['state']['skips'] == 0
assert resume['fingerprint'] == training['state']['fingerprint']
expected_outputs = {'fit/checkpoints/c00000720/' + n: p for n, p in resume['files_sha256'].items()}
expected_outputs['fit/checkpoints/c00000720/resume-receipt.json'] = sha(cp / 'resume-receipt.json')
assert stage['output_files_sha256'] == expected_outputs
raw_plan = zlib.decompress((jr / 'launch/input/v22-plan.zlib').read_bytes())
plan = json.loads(raw_plan)
folder = out / 'stages' / stage['id']
pre = load(jr / 'launch/cpu-preflight.json')
assert plan == load(jr / 'launch/plan.local.json') == load(folder / 'v22-plan.json')
assert hashlib.sha256(raw_plan).hexdigest() == stage['original_plan_sha256'] == pre['plan_sha256']
assert sha(folder / 'notebook.ipynb') == sha(jr / 'launch/kernel/notebook.ipynb') == pre['notebook_sha256']
assert sha(folder / 'v22-worker.py') == sha(jr / 'launch/input-read/v22-worker.py') == pre['worker_sha256']
parent = root / 'outputs/kaggle/v26a-g1d-pilot-03/collected/fit/checkpoints/c00000360/resume-receipt.json'
assert sha(parent) == plan['resume']['receipt_sha256'] and load(parent)['next_position'] == plan['resume']['next_position']
runtime = load(cp / 'input-provenance.json')
assert runtime == load(folder / 'input-provenance.json')
assert not runtime['evaluation_labels_uploaded'] and not runtime['final_states_uploaded']
assert runtime['pool_pins'] == plan['config']['pool_pins'] == {'G1_MIX': 'a9bc7c5073246d0fe2553f2b3bfeafaa11df23f2e1873bdee4d913844a8a29e6'}
assert plan['g1_review']['verdict'] == 'GO'
encoded = dict(plan['files'])
input_members = {}
for item in plan['external_assets']:
    path = jr / 'shared-assets' / item['name']
    assert sha(path) == item['sha256']
    incoming = json.loads(zlib.decompress(path.read_bytes()))
    assert not set(incoming) & set(encoded)
    encoded.update(incoming)
    input_members[item['name']] = item['sha256']
expanded = {n: hashlib.sha256(base64.b64decode(v, validate=True)).hexdigest() for n, v in encoded.items()}
assert expanded == plan['pins'] == runtime['file_pins'] and len(expanded) == 1334
expected_sources = {n: pin for n, pin in expanded.items() if n.startswith(('src/', 'scripts/')) and n.endswith('.py')}
for n, pin in expected_sources.items():
    assert sha(folder / n) == pin
assert set(stage['source_files_sha256']) == set(expected_sources) | {'v22-plan.json', 'v22-worker.py', 'notebook.ipynb', 'input-provenance.json'}
assert stage['seed'] == plan['config']['arm']['seed'] and stage['packages'] == plan['packages']
metadata_path = out / 'receipts' / stage['id'] / 'remote-resources.json'
assert sha(metadata_path) == sha(out.parent / 'training-resources-v279.json')
meta = load(metadata_path)
assert meta['kernel']['isPrivate'] and meta['kernel']['currentVersionNumber'] == 1
assert len(stage['resources']) == len(meta['resources']) + 1 == 5
for item, resource in zip(meta['resources'], stage['resources']):
    assert item['metadata']['isPrivate'] and item['metadata']['currentVersionNumber'] == 1
    assert resource['revision'] == '1' and item['ref'] in resource['url']
    assert resource['files_sha256']
    if item['kind'] == 'datasets':
        assert [v['versionNumber'] for v in item['metadata']['versions']] == [1]
        if item['ref'].endswith(stage['id'] + '-input'):
            input_members.update({n: sha(jr / 'launch/input-read' / n) for n in ('v22-plan.zlib', 'v22-worker.py')})
            assert resource['files_sha256'] == input_members
        else:
            assert resource['files_sha256'] == plan['init_spec']['asr_sha256']
    elif item['ref'].endswith('v26a-g1d-pilot-03'):
        parent_files = {'fit/checkpoints/c00000360/' + n: p for n, p in load(parent)['files_sha256'].items()}
        parent_files['fit/checkpoints/c00000360/resume-receipt.json'] = sha(parent)
        assert resource['files_sha256'] == parent_files
    else:
        init = plan['init_spec']
        expected = {'fit/' + init['adapter_directory'] + '/' + n: p for n, p in init['adapter_sha256'].items()}
        expected['fit/' + init['checkpoint_record']] = init['checkpoint_record_sha256']
        expected['fit/input-provenance.json'] = init['training_provenance_sha256']
        assert resource['files_sha256'] == expected
assert stage['resources'][-1]['files_sha256'] == runtime['base_pins']
assert stage['resources'][-1]['revision'] == plan['model']['base_revision']
for name, pin in load(out / 'manifest.json')['files_sha256'].items():
    path = out / name
    assert sha(path) == pin and not path.is_symlink()
    assert path.suffix not in {'.safetensors', '.pt', '.wav', '.mp3', '.jsonl', '.zlib'}
    assert not re.search(rb'/(?:Users|home)/[A-Za-z0-9_.-]+/', path.read_bytes()), name
prior_pins = {p for s in previous['stages'] for p in s['source_files_sha256'].values()}
novel = [n for n, p in stage['source_files_sha256'].items() if p not in prior_pins]
receipt = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO', 'separate_checker': True,
           'scope': 'Staged c720 training ancestry/source/input/resource identity only. Actual export and complete source-content review remain required; not attachable.',
           'stages': 13, 'inherited_stages': 12, 'new_source_files': len(stage['source_files_sha256']), 'input_files_verified': len(expanded),
           'draft_sha256': sha(out / 'draft.json'), 'manifest_sha256': sha(out / 'manifest.json'),
           'selected_checkpoint_sha256': sha(cp / 'training.json'), 'candidate_adapter_sha256': training['adapter_sha256'],
           'sources_not_in_previous_dossier': novel, 'complete_attachable': False,
           'export_approved': False, 'parity_approved': False, 'image_approved': False, 'final_llm_selected': False}
target.write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt))

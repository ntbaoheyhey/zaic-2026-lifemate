"""Reverify original I13/C2 input bytes and ancestry without rewriting them."""
import base64
import collections
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src']
from lifemate.run_io import atomic_json
from v2010_prepare import unmask
from v208_lr_pilot import recipe as i13_recipe
from v21_training import recipe as c2_recipe

def digest(data):
    return hashlib.sha256(data).hexdigest()

def evidence(path):
    path = Path(path)
    return {'path': str(path), 'sha256': digest(path.read_bytes())}

bus = Path('outputs/handoff/v22')
dest = bus / 'A-source-provenance'
dest.mkdir(exist_ok=True)
g1path = Path('outputs/handoff/v20/g1-manifest-01')
g1 = json.loads((g1path / 'manifest.json').read_text())
g1bytes = (g1path / 'messages.jsonl').read_bytes()
assert digest(g1bytes) == g1['messages_sha256']
g1rows = {r['id']: r for r in map(json.loads, g1bytes.splitlines())}
train_path = Path.home() / 'Downloads/train+public_test/train/train.jsonl'
train_ids = {r['id'] for r in map(json.loads, train_path.read_bytes().splitlines())}
assets = []
for asset in g1['assets']:
    path = Path(asset['path'])
    source = path / 'tasks.json' if path.is_dir() else path
    assert digest(source.read_bytes()) == asset['sha256'], source
    directory = path if path.is_dir() else path.parent
    metadata = {}
    for name in ('report.json', 'manual-audit.json', 'decisions.json', 'usable-ids.json', 'native-conversion.json', 'augmentation-report.json'):
        file = directory / name
        if file.exists():
            metadata[name] = evidence(file)
    assets.append({'source': str(source), 'sha256': asset['sha256'], 'rows': asset['rows'], 'original_receipts': metadata})
jobs = ['v20-i13-lr-b-01', 'v21-c2-seg01-r02', 'v21-c2-seg02-r02', 'v21-c2-seg03', 'v21-c2-seg04', 'v21-c2-seg05']
fragment = json.loads((bus / 'training-reproduction-A/llm-fragment.json').read_text())
stages = []
for job in jobs:
    folder = Path('kaggle/jobs') / job
    plan_path = folder / 'plan.local.json'
    plan_bytes = plan_path.read_bytes()
    plan = json.loads(plan_bytes)
    pre = json.loads((folder / 'preflight.json').read_text())
    cpu = json.loads((folder / 'cpu-preflight.json').read_text())
    prov_path = Path('outputs/kaggle') / job / 'collected/input-provenance.json'
    prov = json.loads(prov_path.read_text())
    assert digest(plan_bytes) == pre['plan_sha256'] == prov['plan_sha256']
    files = {k: base64.b64decode(v, validate=True) for k,v in plan['files'].items()}
    assert set(files) == set(plan['pins']) == set(prov['file_pins'])
    assert all(digest(v) == plan['pins'][k] == prov['file_pins'][k] for k,v in files.items())
    cfg = json.loads(files['bundle/config.json'])
    rows = list(map(json.loads, files['bundle/messages.jsonl'].splitlines()))
    ids = [r['id'] for r in rows]
    assert ids == cfg['source_ids'] and len(ids) == len(set(ids)) == prov['train_sources']
    excluded = set(cfg['excluded_ancestry'])
    assert not any(r['id'] in excluded or r.get('parent_id') in excluded for r in rows)
    assert not any(str(r.get(key, '')).startswith(('public_', 'private_')) for r in rows for key in ('id', 'parent_id'))
    assert not any(r.get('parent_id') and r['parent_id'] not in train_ids for r in rows)
    if job.startswith('v20-i13'):
        i13_recipe(cfg, rows)
        assert all(r == g1rows[r['id']] for r in rows)
        transform = 'Exact original G1 rows in the original seed-2026 shuffled 1600-row order.'
    else:
        c2_recipe(cfg, rows)
        assert all(r == unmask(g1rows[r['id']]) for r in rows)
        transform = 'Exact original G1 gold/B1/B6 rows with the existing deterministic unmask transformation; all 1178 rows match.'
    ev_key = 'bundle/evaluation/data/train/train.jsonl'
    ev = list(map(json.loads, files[ev_key].splitlines()))
    assert all(set(r) <= {'id','audio_text','context','history'} and r['id'] in train_ids for r in ev)
    assert not any('public_test/' in k or 'private_test/' in k or 'final_state' in k for k in files)
    assert pre['heldout_overlap'] == 0 and cpu['passed'] is True
    assert prov['evaluation_labels_uploaded'] is False and prov['final_states_uploaded'] is False
    stage = next(s for s in fragment['stages'] if s['id'] == job)
    snapshot = bus / 'training-reproduction-A/stages' / job
    assert all(digest((snapshot / k).read_bytes()) == v for k,v in stage['source_files_sha256'].items())
    for k,v in stage['source_files_sha256'].items():
        if k in files:
            assert digest(files[k]) == v
    record = {
        'job': job, 'status': 'ORIGINAL_INPUT_BYTES_AND_ANCESTRY_VERIFIED',
        'original_receipts': [evidence(plan_path), evidence(folder/'preflight.json'), evidence(folder/'cpu-preflight.json'), evidence(prov_path)],
        'plan_sha256': prov['plan_sha256'], 'messages_sha256': plan['pins']['bundle/messages.jsonl'],
        'expanded_files_verified': len(files), 'training_rows': len(rows),
        'kinds': dict(collections.Counter(r['kind'] for r in rows)),
        'source_ids_sha256': digest(json.dumps(ids, separators=(',',':')).encode()),
        'original_g1_lineage': transform, 'heldout_ancestry_overlap': 0,
        'test_source_ids': 0, 'unknown_train_parents': 0,
        'visible_train_evaluation_rows': len(ev), 'visible_evaluation_fields_only': True,
        'evaluation_labels_uploaded': False, 'final_states_uploaded': False,
        'source_snapshot_files_verified': len(stage['source_files_sha256']),
        'original_input_resources': stage['resources'],
        'data_and_source_bytes_changed': False,
    }
    atomic_json(dest / (job + '-input-reverification.json'), record)
    stages.append({'job':job,'receipt':str(dest/(job+'-input-reverification.json')),'sha256':digest((dest/(job+'-input-reverification.json')).read_bytes()), 'training_rows':len(rows),'files_verified':len(files)})
summary = {
    'time':datetime.now().astimezone().isoformat(),
    'status':'SIX_ORIGINAL_INPUTS_REVERIFIED',
    'g1_manifest':evidence(g1path/'manifest.json'),
    'g1_messages_sha256':g1['messages_sha256'],
    'official_train_source_sha256':digest(train_path.read_bytes()),
    'original_synthetic_and_augmentation_assets':assets,
    'stages':stages,
    'reverification_scope':'Original plan, preparation receipt, executed provenance, every expanded file, source snapshot and exact G1 ancestry. No replacement input, no source edit, no model load, no GPU run.',
    'source_guard_status':'C historical source scan remains unchanged and unresolved. These input receipts do not claim a passing source-code lexical scan.',
    'raw_rows_embedded':False,
}
atomic_json(dest/'i13-c2-input-reverification.json', summary)
print(json.dumps({'status':summary['status'],'stages':len(stages),'expanded_files':sum(s['files_verified'] for s in stages),'path':str(dest/'i13-c2-input-reverification.json')}))

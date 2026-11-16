"""Finalize only the prospectively selected parents after manual paraphrase review."""
import copy
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from transformers import AutoTokenizer
from v19_family_holdout import families
from v19_paraphrase import validate_variants
from v19_synthetic import load_runtime
from v19_synthetic_training import render_complete, verified_trajectory
from v19_train_core import source_weights, validate_rows

repo = Path.cwd()
root = repo / 'outputs/handoff/v19'
out = root / 'r2-mix-v193-01'
teacher = repo / 'outputs/kaggle/v193-u2-paraphrase-01/results-core'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
load = lambda p: json.loads(p.read_text())
selection = load(out / 'selection.json')
audit = load(root / 'paraphrase-v193-01/manual-audit.json')
review = load(out / 'manual-selection.json')
assert audit['passed'] and audit['correct'] >= 18 and audit['reviewed'] == 20
assert audit['attempts_sha256'] == sha(teacher / 'paraphrases/attempts.jsonl')
assert review['attempts_sha256'] == audit['attempts_sha256']
assert review['selection_sha256'] == sha(out / 'selection.json')
gold_root = root.parent / 'v15/b-training-data-02/none'
assert selection['pins']['gold_pairs'] == sha(gold_root / 'pairs.jsonl')
assert selection['pins']['family_partition'] == sha(root / 'u11-fam120-v193-01/family-partition.json')
assert selection['pins']['b1_accepted'] == sha(root / 'b1-value20-v193-01/accepted-trajectories.jsonl')
attempts = [json.loads(x) for x in (teacher / 'paraphrases/attempts.jsonl').read_text().splitlines()]
by_attempt = {a['id']: a for a in attempts}
assert len(attempts) == len(by_attempt)
requests = {r['id']: r for r in load(root / 'paraphrase-v193-01/requests.json')}
tasks, outcomes = {}, {}
for name in ('u2-pilot50-v192b-03', 'u2-scale1900-v192b-01'):
    tasks.update({t['id']: t for t in load(root / name / 'tasks.json')})
    outcomes.update({o['id']: o for o in load(root / name / 'outcomes.json')})
base = [json.loads(x) for x in (out / 'base-native-pairs.jsonl').read_text().splitlines()]
base_sources = load(out / 'base-sources.json')
base_by_source = defaultdict(list)
for row in base:
    base_by_source[row['source_id']].append(row)
rows = [r for r in base if base_sources[r['source_id']]['group'] == 'gold']
sources = {sid: s for sid, s in base_sources.items() if s['group'] == 'gold'}
catalog = load(root / 'u2-scale1900-v192b-01/catalog.json')
flat = {t['name']: t for a in catalog['apps'] for t in a['tools']}
runtime = load_runtime(root / 'fc44-input-01/zaic_tools')
tokenizer = AutoTokenizer.from_pretrained(repo / 'models/hf-qwen3.5-4b', local_files_only=True)
eos_ids = {tokenizer.eos_token_id}
covered, excluded, retained = set(), [], []
reviews = {r['id']: r for r in review['parents']}
assert set(reviews) == set(selection['synthetic_parent_ids'])
for sid in selection['synthetic_parent_ids']:
    manual = reviews[sid]
    if not manual['accepted']:
        excluded.append({'id': sid, 'reason': manual['reason'], 'original_and_variant_excluded': True})
        continue
    attempt = by_attempt[sid]
    accepted, rejected = validate_variants(requests[sid], attempt['response'])
    assert accepted == attempt['variants'] and 'no_eos' not in attempt['rejections']
    variant = accepted[manual['accepted_variant_index']]
    assert manual['variant_sha256'] == hashlib.sha256(variant.encode()).hexdigest()
    task = copy.deepcopy(tasks[sid])
    task['id'] = sid + '-paraphrase'
    task['visible_input']['request'] = variant
    outcome = copy.deepcopy(outcomes[sid])
    outcome['id'] = task['id']
    trajectory = verified_trajectory(task, outcome, catalog, lambda t: runtime.Session(t['id'], copy.deepcopy(t['initial_state']), catalog))
    rendered = render_complete(trajectory, flat, tokenizer, eos_ids)
    original = base_by_source[sid]
    assert [(r['step'], r['completion'], r['terminal']) for r in rendered] == [(r['step'], r['completion'], r['terminal']) for r in original]
    sources[sid] = copy.deepcopy(base_sources[sid])
    sources[task['id']] = copy.deepcopy(base_sources[sid])
    rows.extend(original)
    rows.extend(rendered)
    covered |= families(task)
    retained.append(sid)
assert covered == set(selection['covered_families']), 'Frozen whole-parent exclusions lost TRAIN family coverage; no replacement'
assert not covered & set(selection['heldout_families'])
assert 0 < len(rows) <= 640
config = load(gold_root / 'config.json')
config.update(
    id='R2-synthetic-pilot-01', recipe='v19-R2', epochs=1,
    expected_pairs=len(rows), optimizer_updates=math.ceil(len(rows) / 8),
    eligible_train_sources=config['allowed_sources'], allowed_sources=sorted(sources),
    sources=sources, heldout_families=selection['heldout_families'],
    source_balance='equal-groups-parents-variants', wall_budget_seconds=14400,
    training_budget_seconds=10800, save_reserve_seconds=300,
    versions={'torch': '2.11.0', 'transformers': '5.13.0', 'peft': '0.21.2',
              'accelerate': '1.12.0', 'safetensors': '0.8.0', 'huggingface-hub': '1.10.1',
              'flash-linear-attention': '0.6.0', 'fla-core': '0.6.0', 'bitsandbytes': '0.50.2'},
    checkpoint_policy={'planned_updates': math.ceil(len(rows) / 8), 'percentages': [50, 75, 100, 125], 'wall_seconds': 43200, 'retain_all': True},
)
config['provenance'] = {
    'selection_sha256': sha(out / 'selection.json'),
    'base_pairs_sha256': sha(out / 'base-native-pairs.jsonl'),
    'paraphrase_attempts_sha256': audit['attempts_sha256'],
    'manual_audit_sha256': sha(root / 'paraphrase-v193-01/manual-audit.json'),
    'manual_selection_sha256': sha(out / 'manual-selection.json'),
    'family_partition_sha256': selection['pins']['family_partition'],
    'gold_pairs_sha256': selection['pins']['gold_pairs'],
    'coverage': 'Frozen complete gold/B1 parents and paired original/paraphrase U2 TRAIN parents only',
}
validate_rows(rows, config)
weights = source_weights(rows, config)
mass = Counter()
for r, weight in zip(rows, weights, strict=True):
    mass[sources[r['source_id']]['group']] += weight
assert abs(mass['gold'] - mass['synthetic']) < 1e-8
# Check every stored token count against the actual local pinned tokenizer.
for r in rows:
    prompt = tokenizer.encode(r['prompt'], add_special_tokens=False)
    completion = tokenizer.encode(r['completion'], add_special_tokens=False)
    assert len(prompt) == r['prompt_tokens'] and len(completion) == r['completion_tokens']
    assert completion[-1] in eos_ids
for name, content in [('pairs.jsonl', ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), ('config.json', json.dumps(config, indent=2) + '\n')]:
    with (out / name).open('x') as f:
        f.write(content)
final = {
    'training_ready': True, 'manual_semantic_gate': True, 'heldout_overlap': 0,
    'pairs_sha256': sha(out / 'pairs.jsonl'), 'config_sha256': sha(out / 'config.json'),
    'selection_sha256': sha(out / 'selection.json'), 'source_count': len(sources),
    'decisions': len(rows), 'updates': config['optimizer_updates'], 'tokens': sum(r['total_tokens'] for r in rows),
    'max_tokens': max(r['total_tokens'] for r in rows), 'retained_synthetic_parents': retained,
    'excluded_synthetic_parents': excluded, 'covered_train_families': sorted(covered),
    'loss_mass': dict(mass), 'all_rows_token_counts_verified': True,
    'training_quality_measured': False, 'u11_selector': 'disabled',
}
(out / 'final-audit.json').write_text(json.dumps(final, indent=2) + '\n')
print(json.dumps({k: v for k, v in final.items() if k not in ('retained_synthetic_parents', 'covered_train_families')}))

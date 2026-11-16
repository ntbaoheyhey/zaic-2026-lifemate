import json
from collections import Counter, defaultdict
from pathlib import Path

from r11_curate_generation import verified_source
from r11_rationalize import digest
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json, timestamp

OUT = Path('outputs/v11-r32-observation-audit-01.json')
assert not OUT.exists()
root = Path('data')
runtime = load_runtime(root, 'train')
catalog = tools_from_catalog(root, 'train')
catalog = {r['name']: r for r in catalog} if isinstance(catalog, list) else catalog
raw = {r['id']: r for r in read_jsonl(root / 'train/train.jsonl')}
heldout = set(json.loads(Path('outputs/v8-r-agent-heldout-150-01/manifest.json').read_text())['ids'])
prepared = json.loads(Path('outputs/p4-training-partition-01/manifest.json').read_text())
allowed = set(prepared['partitions']['train']) - heldout
assert not allowed & set(prepared['partitions']['train-heldout'])

def lists(value, prefix=''):
    result = {}
    if isinstance(value, dict):
        for key, item in value.items():
            result.update(lists(item, prefix + '/' + key))
    elif isinstance(value, list):
        result[prefix] = len(value)
    return result

gold = {}
details = []
inputs = ['outputs/v11-r32-observation-audit-plan-01.json']
for shard in range(3):
    directory = Path(f'outputs/v11-r3-expand-part{shard}-collection-01')
    source, reportpath, report, rows = verified_source(directory)
    reviewpath = Path(f'outputs/v11-r3-expand-part{shard}-semantic-review-01.json')
    review = {r['id']: r for r in json.loads(reviewpath.read_text())['decisions']}
    inputs += [str(source), str(reportpath), str(reviewpath)]
    audited = {r['id']: r for r in report['details']}
    for row in rows:
        sid = row['source_id']
        assert sid in allowed
        if sid not in gold:
            env = runtime.ToolEnv('train', sid, root=root)
            observations = defaultdict(list)
            for call in raw[sid]['label']['tool_calls']:
                result = env.call(call['name'], call.get('arguments', {}))
                if catalog[call['name']].get('kind') == 'read':
                    observations[call['name']].append(result)
            gold[sid] = observations
        is_gold = audited[row['id']]['exact_gold_calls']
        group = 'exact_gold' if is_gold else ('review_keep' if review[row['id']]['keep'] else 'review_reject')
        empty_reads, differential = [], []
        for step in row['steps']:
            name = step['action']['name']
            if catalog[name].get('kind') != 'read':
                continue
            sizes = lists(step['result'])
            empties = [p for p, n in sizes.items() if n == 0]
            if empties:
                empty_reads.append({'tool': name, 'paths': empties})
            same_tool_gold = gold[sid].get(name, [])
            for path in empties:
                # Existential nonempty counterpart is only a review flag;
                # repeated same-tool calls can legitimately differ.
                if any(lists(observation).get(path, 0) > 0 for observation in same_tool_gold):
                    differential.append({'tool': name, 'path': path})
        details.append({'id': row['id'], 'source_id': sid, 'group': group,
                        'empty_reads': empty_reads, 'differential': differential})
counts = {}
for group in ['exact_gold', 'review_keep', 'review_reject']:
    subset = [r for r in details if r['group'] == group]
    counts[group] = {'rows': len(subset), 'any_empty': sum(bool(r['empty_reads']) for r in subset),
                     'differential': sum(bool(r['differential']) for r in subset)}
result = {'time': timestamp(), 'counts': counts, 'sources': len(gold),
          'details': details, 'input_sha256': {p: digest(p) for p in inputs},
          'code_sha256': digest(__file__),
          'scope': 'CPU TRAIN-only observational audit; no model input, data, curation or inference changes. Same-tool empty comparison is exploratory review triage, not a semantic success verifier.'}
assert len(details) == 562 and len({r['id'] for r in details}) == 562
atomic_json(OUT, result)
print(json.dumps(counts))
print(json.dumps([r for r in details if r['differential']], ensure_ascii=False))

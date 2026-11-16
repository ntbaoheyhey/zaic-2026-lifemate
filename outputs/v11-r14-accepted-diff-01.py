"""Read-only CPU diff of accepted R3 calls against train gold; no selection changes."""
import argparse
import collections
import json
import unicodedata
from pathlib import Path

from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.evaluate import call_matches, token_f1
from lifemate.run_io import atomic_json, timestamp
from r11_rationalize import digest


def tokens(value):
    return collections.Counter(unicodedata.normalize('NFC', value).lower().split())


p = argparse.ArgumentParser()
p.add_argument('--sources', type=Path, nargs='+', required=True)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
assert not a.output.exists() and not a.output.is_absolute()
planpath = Path('outputs/v11-r3-pilot-plan-01.json')
plan = json.loads(planpath.read_text())
assert digest('data/train/train.jsonl') == plan['dataset_sha256']
raw = {r['id']: r for r in read_jsonl('data/train/train.jsonl') if r['id'] in plan['ids']}
catalog = {x['name']: x for x in tools_from_catalog(Path('data'), 'train')}
counts, fields, details, shas, seen = collections.Counter(), collections.Counter(), [], {}, set()
for source in a.sources:
    reportpath = source / 'report.json'
    report = json.loads(reportpath.read_text())
    data = source / 'stripped-trajectories.jsonl'
    assert digest(data) == report['files_sha256'][str(data)]
    shas.update({str(v): digest(v) for v in [reportpath, data]})
    for row in read_jsonl(data):
        assert row['id'] not in seen
        seen.add(row['id'])
        actual = [s['action'] for s in row['steps']]
        gold = raw[row['source_id']]['label']['tool_calls']
        if actual == gold:
            counts['exact_gold_calls'] += 1
            continue
        counts['nonidentical_calls'] += 1
        # Successful F1=1 requires a complete one-to-one matching under the proxy.
        owners = {}
        def augment(i, visited):
            for j, expected in enumerate(gold):
                if j in visited or not call_matches(actual[i], expected, catalog):
                    continue
                visited.add(j)
                if j not in owners or augment(owners[j], visited):
                    owners[j] = i
                    return True
            return False
        assert len(actual) == len(gold) and all(augment(i, set()) for i in range(len(actual)))
        differences = []
        for j, i in sorted(owners.items()):
            pred, expected = actual[i], gold[j]
            props = catalog[expected['name']]['parameters']['properties']
            for key, value in expected.get('arguments', {}).items():
                got = pred['arguments'][key]
                if got == value:
                    continue
                assert props[key].get('x-match') == 'fuzzy'
                gt, pt = tokens(value), tokens(got)
                kind = 'same_token_multiset' if gt == pt else 'gold_token_omission' if gt - pt and not pt - gt else 'extra_predicted_tokens' if pt - gt and not gt - pt else 'mixed_token_change'
                fields[kind] += 1
                differences.append({'tool': expected['name'], 'field': key, 'kind': kind, 'token_f1': token_f1(got, value), 'omitted_gold_tokens': list((gt - pt).elements()), 'added_tokens': list((pt - gt).elements())})
        bucket = 'fuzzy_argument_only' if differences and all(i == j for j, i in owners.items()) else 'call_permutation_only' if not differences else 'permutation_and_fuzzy_argument'
        counts[bucket] += 1
        details.append({'id': row['id'], 'source_id': row['source_id'], 'bucket': bucket, 'differences': differences})
result = {'time': timestamp(), 'sources': [str(s) for s in a.sources], 'accepted': len(seen), 'counts': dict(counts), 'changed_fields': dict(fields), 'details': details, 'scope': 'TRAIN proxy accepted targets only. Fuzzy-match differences are not new tool structure or proven semantic equivalence. No change to frozen expansion gate or accepted dataset.', 'input_sha256': {str(planpath): digest(planpath), 'src/lifemate/evaluate.py': digest('src/lifemate/evaluate.py'), **shas}}
atomic_json(a.output, result)
print(json.dumps({k: result[k] for k in ['accepted', 'counts', 'changed_fields']}))

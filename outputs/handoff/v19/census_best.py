"""Local diagnostics only; never export these records into training or inference."""
import collections
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.evaluate import call_matches, token_f1
from r11_argument_audit import align

out = Path('outputs/handoff/v19')
root = Path(os.environ['LIFEMATE_DATA_ROOT'])
rows = {r['id']: r for r in read_jsonl(root / 'train/train.jsonl')}
catalog = tools_from_catalog(root, 'train')
prefixes = {
    'a035': Path('outputs/kaggle/v182-w1-next-a152-01/results-core'),
    'a050': Path('outputs/kaggle/v182-w1-a050-a152-01/results-core'),
}
variants = {}
for variant, base in prefixes.items():
    folder = base / 'measurements' / variant / 'a152'
    variants[variant] = {
        'predictions': {r['id']: r for r in read_jsonl(folder / 'predictions.jsonl')},
        'traces': {r['id']: r for r in read_jsonl(folder / 'predictions.traces.jsonl')},
        'metrics': {r['id']: r for r in json.loads((base / 'local-metrics.json').read_text())['details']},
    }
ids = set(variants['a035']['predictions'])
assert len(ids) == 152 and all(set(v[k]) == ids for v in variants.values() for k in v)

def primary(sid, variant):
    v = variants[variant]
    p, t, d = (v[k][sid] for k in ('predictions', 'traces', 'metrics'))
    pred, gold = p['tool_calls'], rows[sid]['label']['tool_calls']
    if d['score_with_recorded_timeouts'] == 1:
        return 'PERFECT'
    if t['timed_out']:
        return 'TIMEOUT'
    if not pred:
        return 'EMPTY'
    pn, gn = (collections.Counter(c['name'] for c in a) for a in (pred, gold))
    extra, missing = pn - gn, gn - pn
    if extra:
        return 'TOOL-WRONG' if missing else 'TOOL-EXTRA'
    differences = []
    for pi, gi in align(pred, gold).items():
        pc, gc = pred[pi], gold[gi]
        if call_matches(pc, gc, catalog):
            continue
        props = catalog[pc['name']]['parameters'].get('properties', {})
        for key in sorted(pc['arguments'].keys() | gc['arguments'].keys()):
            pv, gv = pc['arguments'].get(key, '<MISSING>'), gc['arguments'].get(key, '<MISSING>')
            spec = props.get(key, {})
            if json.dumps(pv, sort_keys=True) == json.dumps(gv, sort_keys=True) or (spec.get('x-match') == 'fuzzy' and token_f1(pv, gv) > .6):
                continue
            if pv == '<MISSING>':
                kind = 'ARG-MISSING'
            elif spec.get('x-ref') or key == 'id' or key.endswith('_id'):
                kind = 'ARG-ID'
            elif any(w in key for w in ('date', 'time', 'start', 'end', 'due', 'duration', 'since', 'until')):
                kind = 'ARG-TIME'
            elif isinstance(gv, bool) or type(pv) != type(gv) or 'enum' in spec or 'unit' in key or gv == '<MISSING>':
                kind = 'ARG-FORMAT'
            elif isinstance(gv, (int, float)):
                kind = 'ARG-NUM'
            else:
                kind = 'ARG-NAME'
            differences.append(kind)
    if differences:
        return collections.Counter(differences).most_common(1)[0][0]
    return 'TOOL-MISSING'

records = []
for sid in sorted(ids):
    before, after = (variants[v]['metrics'][sid]['score_with_recorded_timeouts'] for v in ('a050', 'a035'))
    texts = [[s['text'] for s in variants[v]['traces'][sid]['asr_segments']] if 'asr_segments' in variants[v]['traces'][sid] else None for v in ('a050', 'a035')]
    records.append({'id': sid, 'score_before': before, 'score_after': after, 'delta': after-before,
                    'bucket_before': primary(sid, 'a050'), 'bucket_after': primary(sid, 'a035'),
                    'asr_identical': texts[0] == texts[1] if all(t is not None for t in texts) else None,
                    'calls_identical': variants['a050']['predictions'][sid]['tool_calls'] == variants['a035']['predictions'][sid]['tool_calls']})
summary = {'samples': 152, 'score_before': sum(r['score_before'] for r in records)*100/152,
           'score_after': sum(r['score_after'] for r in records)*100/152,
           'improved': sum(r['delta'] > 0 for r in records), 'regressed': sum(r['delta'] < 0 for r in records),
           'asr_identical': sum(r['asr_identical'] is True for r in records),
           'asr_pair_missing': sum(r['asr_identical'] is None for r in records),
           'calls_changed': sum(not r['calls_identical'] for r in records),
           'changed_scores': [r for r in records if r['delta']], 'buckets': {}}
for v, label in [('a050', 'before'), ('a035', 'after')]:
    buckets = {}
    for r in records:
        bucket = r['bucket_'+label]
        buckets.setdefault(bucket, {'count': 0, 'loss_points': 0})
        buckets[bucket]['count'] += 1
        buckets[bucket]['loss_points'] += (1-r['score_'+label])*100/152
    summary['buckets'][v] = buckets
(out/'a035-a050-A152-census.json').write_text(json.dumps({'summary':summary,'records':records},indent=2)+'\n')

inputs = {r['id']:r for r in read_jsonl(root/'public_test/public_test.jsonl')}
train_apps = {a['id'] for a in json.loads((root/'train/train_tools_catalog.json').read_text())['apps']}
public, pins = {}, {}
for v in ('a050','a035'):
    folder=Path('outputs/submissions')/f'v18-w1-{v}-01'
    public[v]={}
    for k,n in [('predictions','predictions.jsonl'),('traces','predictions.traces.jsonl')]:
        p=folder/n;public[v][k]={r['id']:r for r in read_jsonl(p)}
        assert set(public[v][k])==set(inputs) and len(inputs)==634
        pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
counts=collections.Counter(); changed=[]; by_tool={v:collections.Counter() for v in public}
arms={v:collections.Counter() for v in public};timeout_apps={v:collections.Counter() for v in public}
for sid,row in inputs.items():
    old,new=[public[v]['predictions'][sid]['tool_calls'] for v in ('a050','a035')]
    novel=set(row['context']['installed_apps'])-train_apps
    counts['empty_to_calls']+=not old and bool(new);counts['calls_to_empty']+=bool(old) and not new
    counts['both_empty']+=not old and not new;counts['calls_changed']+=old!=new
    tool_sets=[]
    for v,calls in [('a050',old),('a035',new)]:
        t=public[v]['traces'][sid]
        tools={c['name'] for c in calls if c['name'].split('.',1)[0] in novel};tool_sets.append(tools)
        by_tool[v].update(tools)
        arms[v]['empty']+=not calls;arms[v]['calls']+=len(calls);arms[v]['unseen_call_samples']+=bool(tools)
        arms[v]['timeouts']+=t['timed_out'];arms[v]['generation_budget_stop']+=t['stop_reason']=='generation_budget_stop'
        arms[v]['execution_errors']+=bool(t['execution_error'])
        generations = {}
        for step in t.get('trace', []):
            key = step['step']
            value = step.get('generated_tokens', 0) or 0
            assert key not in generations or generations[key] == value
            generations[key] = value
        arms[v]['recorded_generated_tokens']+=sum(generations.values()) + ((t.get('terminal_generation') or {}).get('generated_tokens',0) or 0)
        if t['timed_out']:timeout_apps[v].update(row['context']['installed_apps'].keys())
    if old!=new:changed.append({'id':sid,'empty_before':not old,'empty_after':not new,'new_unseen_tools':sorted(tool_sets[1]-tool_sets[0]),'removed_unseen_tools':sorted(tool_sets[0]-tool_sets[1])})
result={'label_free':True,'samples':634,'counts':dict(counts),'arms':arms,'unseen_tool_sample_counts':by_tool,
        'timeout_installed_app_exposure':timeout_apps,'changed_samples':changed,'provenance':pins,
        'limitations':'Calls and tokens are descriptive, not correctness. Timeout traces may omit generated tokens. Installed app exposure is nonexclusive and does not assign timeout causation. No per-ID tuning, training or demos.'}
(out/'a035-a050-public-census.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'a152':summary,'public_counts':counts,'public_arms':arms},indent=2))

import collections
import json
from pathlib import Path
from autopilot_state import atomic_write, now
from cuda_latency import digest
from diagnose_v10 import selected
from l10_dynamic_fewshot import DynamicBank
from p11_mmr_quota import MMRQuotaBank
from lifemate.data import make_input, read_jsonl, select_rows
from retrieval_public_gate import load_retrieval_reference

root = Path('../../../Downloads/train+public_test')
job = Path('outputs/kaggle/v11-p-retrieval-a152-01')
run, reference = load_retrieval_reference(job, job / 'score-01.json', 'main-mmr-quota')
package = json.loads((job / 'results/package.json').read_text())
for name in ['scripts/p11_mmr_quota.py', 'scripts/l10_dynamic_fewshot.py', 'src/lifemate/fewshot.py']:
    assert digest(name) == package['files_sha256'][name]
bank = MMRQuotaBank(job / 'payload/package/data/fewshot', job / 'payload/package/data/train-membership.json')
assert bank.pin == reference['retrieval']['pin']
local_bank = MMRQuotaBank('outputs/e5-fewshot-bank-v4-02')
assert bank.examples == local_bank.examples
demos = {r['id']: r for r in bank.examples}
all_names = set().union(*(set(r['tool_names']) for r in bank.examples))
details = []

def audit(row, item, mode, selected_ids, wanted):
    apps = set(item['context']['installed_apps'])
    allowed = {n for app in item['context']['installed_apps'].values() for n in app['tools']} | {'sys.ask_missing_info'}
    eligible = [r for r in bank.examples if r['id'] != row['id'] and apps & set(r['apps']) and set(r['tool_names']) <= allowed]
    top32 = DynamicBank.candidates(bank, item, allowed, row['id'])
    ranked = bank.candidates(item, allowed, row['id'])
    assert set(selected_ids) <= {r['id'] for r in ranked}
    names = lambda rows: set().union(*(set(r['tool_names']) for r in rows))
    stages = [all_names, names(eligible), names(top32), names(ranked), names([demos[i] for i in selected_ids])]
    assert all(b <= a for a, b in zip(stages, stages[1:]))
    buckets = collections.defaultdict(list)
    labels = ['absent_bank', 'ineligible', 'outside_bm25_top32', 'filtered_quota', 'not_selected_within_budget', 'exposed']
    for name in sorted(wanted):
        stage = next((i for i, nameset in enumerate(stages) if name not in nameset), 5)
        buckets[labels[stage]].append(name)
    assert sum(len(v) for v in buckets.values()) == len(wanted)
    details.append({'id': row['id'], 'mode': mode, 'wanted_names': len(wanted),
                    'eligible_demos': len(eligible), 'top32_demos': len(top32),
                    'selected_ids': selected_ids, 'buckets': dict(buckets)})

taxonomy = json.loads(Path('outputs/v11-p/research45-kaggle-tool-support-01.details.json').read_text())
target = {c['id']: c for c in taxonomy if c['arm'] == 'main-mmr-quota' and c['primary_category'] == 'wrong_tool' and c['coverage_observed']}
traces = {r['id']: r for r in read_jsonl(job / 'results/paired-retrieval/audio152-main-mmr-quota.traces.jsonl')}
devrows = select_rows(root, 'train', 'outputs/dev-ab.json', 'dev-A')
for row in devrows:
    if row['id'] not in target:
        continue
    trace = traces[row['id']]
    mapping = {x['audio']: x['text'] for x in trace['asr_segments']}
    audit(row, make_input(row, 'train', mapping), 'kaggle_missing_tool_names', trace['fewshot']['turns'][0]['source_ids'], set(target[row['id']]['missing_tools']))
assert len(details) == 37
assert sum(c['wanted_names'] for c in details) == 51
assert sum(len(c['buckets'].get('exposed', [])) for c in details) == 23

heldout = selected(root, 'train-heldout')
assert len(heldout) == 150 and not {r['id'] for r in heldout} & set(demos)
old_plan = json.loads(Path('research/lifemate/v11-p-research33-plan.json').read_text())
assert digest(old_plan['data']['cached_asr']) == old_plan['data']['cached_asr_sha256']
transcripts = json.loads(Path(old_plan['data']['cached_asr']).read_text())
priorfile = Path('outputs/v11-p/research13-mmr-risk-01.json')
prior = json.loads(priorfile.read_text())
frozen = {(r['id'], r['mode']): r['arms']['mmr_quota'] for r in prior['details']}
for row in heldout:
    wanted = {c['name'] for c in row['label']['tool_calls']}
    for mode in ['gold', 'audio']:
        if mode == 'audio' and row['id'] not in old_plan['data']['complete_asr_ids']:
            continue
        selection = frozen[row['id'], mode]
        audit(row, make_input(row, 'train', transcripts if mode == 'audio' else None), 'heldout_' + mode, selection['ids'], wanted)
        assert len(details[-1]['buckets'].get('exposed', [])) == selection['covered_names']

summary = {}
for mode in ['kaggle_missing_tool_names', 'heldout_gold', 'heldout_audio']:
    items = [c for c in details if c['mode'] == mode]
    counter = collections.Counter()
    for case in items:
        counter.update({k: len(v) for k, v in case['buckets'].items()})
    summary[mode] = {'samples': len(items), 'wanted_tool_name_instances': sum(c['wanted_names'] for c in items), 'buckets': dict(counter)}
for mode, expected in [('gold', 150), ('audio', 149)]:
    actual = summary['heldout_' + mode]
    assert actual['samples'] == expected
    assert actual['buckets'].get('exposed', 0) == prior['stats']['mmr_quota'][mode]['covered_names']
out = Path('outputs/v11-p/research46-coverage-stages-01.json')
assert not out.exists()
atomic_write(out, {'time': now(), 'plan': 'research/lifemate/v11-p-research46-plan.json',
                  'bank_pin': bank.pin, 'prior_heldout_report_sha256': digest(priorfile),
                  'gate_score_sha256': digest(job / 'score-01.json'), 'summary': summary,
                  'model_loaded': False, 'ToolEnv_created': False,
                  'limitations': ['Set coverage only, not recoverable task score or causal attribution.',
                                  'Final selection gap combines order,3demo cap and token fitting; no isolated cause assumed.',
                                  'Kaggle denominator contains missing predicted names only; heldout denominator contains all required names.',
                                  'Heldout cachedASR comes from older platform and cannot qualify agent gains.']})
atomic_write(out.with_suffix('.details.json'), details)
print(json.dumps(summary))

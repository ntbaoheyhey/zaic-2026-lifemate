import collections
import json
from pathlib import Path
from autopilot_state import atomic_write, now
from cuda_latency import digest
from lifemate.data import read_jsonl, select_rows
from retrieval_public_gate import load_retrieval_reference

job = Path('outputs/kaggle/v11-p-retrieval-a152-01')
run, reference = load_retrieval_reference(job, job / 'score-01.json', 'main-mmr-quota')
package = json.loads((job / 'results/package.json').read_text())
bankfile = job / 'payload/package/data/fewshot/examples.jsonl'
assert digest(bankfile) == package['files_sha256']['data/fewshot/examples.jsonl']
demos = {x['id']: x for x in read_jsonl(bankfile)}
rows = select_rows(Path('../../../Downloads/train+public_test'), 'train', 'outputs/dev-ab.json', 'dev-A')
priorfile = Path('outputs/v11-p/research44-kaggle-attribution-01.details.json')
prior = {x['id']: x for x in json.loads(priorfile.read_text())}
ids = {r['id'] for r in rows}
assert len(ids) == 152 and ids == set(prior)
cases = []
for index, arm in enumerate(['main-e5', 'main-mmr-quota']):
    path = job / 'results/paired-retrieval' / f'audio152-{arm}.jsonl'
    preds = {r['id']: r for r in read_jsonl(path)}
    traces = {r['id']: r for r in read_jsonl(path.with_suffix('.traces.jsonl'))}
    assert set(preds) == set(traces) == ids
    for row in rows:
        sid = row['id']
        gold = {c['name'] for c in row['label']['tool_calls']}
        predicted = {c['name'] for c in preds[sid]['tool_calls']}
        trace = traces[sid]
        coverage_observed = 'retrieval_arm' in trace
        if coverage_observed:
            assert trace['retrieval_arm'] == arm
        else:
            assert trace['watchdog_fired'] and trace['timed_out'] and 'fewshot' not in trace
        if arm == 'main-mmr-quota' and coverage_observed:
            assert trace['retrieval_pin'] == reference['retrieval']['pin']
        turns = trace.get('fewshot', {}).get('turns', [])
        selected = turns[0]['source_ids'] if turns else []
        assert all(i in demos for t in turns for i in t['source_ids'])
        exposed = set().union(*(set(demos[i]['tool_names']) for i in selected))
        later = [set().union(*(set(demos[i]['tool_names']) for i in t['source_ids'])) for t in turns[1:]]
        missing = gold - predicted
        wrong = predicted - gold
        cases.append({
            'id': sid, 'arm': arm, 'primary_category': prior[sid]['categories'][index],
            'coverage_observed': coverage_observed,
            'candidate_wrong_tool_group': prior[sid]['categories'][1] == 'wrong_tool',
            'false_empty': bool(gold) and not predicted,
            'required': len(gold), 'required_covered': len(gold & exposed),
            'missing_required': len(missing), 'missing_required_in_demos': len(missing & exposed),
            'wrong_predicted': len(wrong), 'wrong_predicted_in_demos': len(wrong & exposed),
            'first_turn_demos': len(selected), 'no_recorded_demos': not selected,
            'all_required_covered': gold <= exposed,
            'all_missing_present': bool(missing) and missing <= exposed,
            'some_missing_absent_from_demos': bool(missing - exposed),
            'some_wrong_exposed': bool(wrong & exposed),
            'demo_selection_changed_later': any(t['source_ids'] != selected for t in turns[1:]),
            'required_demo_coverage_lost_later': any(bool((gold & exposed) - later_exposed) for later_exposed in later),
            'missing_tools': sorted(missing), 'missing_tools_exposed': sorted(missing & exposed),
            'wrong_tools': sorted(wrong),
        })

def aggregate(items):
    keys = ['required', 'required_covered', 'missing_required', 'missing_required_in_demos',
            'wrong_predicted', 'wrong_predicted_in_demos', 'all_required_covered',
            'all_missing_present', 'some_missing_absent_from_demos', 'some_wrong_exposed',
            'demo_selection_changed_later', 'required_demo_coverage_lost_later', 'no_recorded_demos']
    known = [x for x in items if x['coverage_observed']]
    return {'samples': len(items), 'coverage_observed': len(known),
            'coverage_unavailable': len(items) - len(known),
            **{k: sum(x[k] for x in known) for k in keys}}

summaries = {}
for arm in ['main-e5', 'main-mmr-quota']:
    items = [c for c in cases if c['arm'] == arm]
    summaries[arm] = {
        'all152': aggregate(items),
        'own_wrong_tool_group': aggregate([c for c in items if c['primary_category'] == 'wrong_tool']),
        'same38_mmr_wrong_tool_cases': aggregate([c for c in items if c['candidate_wrong_tool_group']]),
        'false_empty': aggregate([c for c in items if c['false_empty']]),
    }
assert summaries['main-mmr-quota']['own_wrong_tool_group']['samples'] == 38
assert summaries['main-mmr-quota']['false_empty']['samples'] == 8
assert summaries['main-e5']['false_empty']['samples'] == 8
out = Path('outputs/v11-p/research45-kaggle-tool-support-01.json')
assert not out.exists()
result = {'time': now(), 'plan': 'research/lifemate/v11-p-research45-plan.json',
          'score_sha256': digest(job / 'score-01.json'), 'taxonomy_sha256': digest(priorfile),
          'demo_bank_sha256': digest(bankfile), 'summaries': summaries,
          'limitations': ['Tool-name sets ignore arguments, order and multiplicity.',
                         'Recorded first-turn selection, with later coverage loss counted separately; all coverage statistics exclude hard-timeout traces without selection metadata.',
                         'Associations only: missing demos do not establish a cause or recoverable score.',
                         'No new inference, replay, public analysis, threshold selection, or recipe changes.']}
atomic_write(out, result)
atomic_write(out.with_suffix('.details.json'), cases)
print(json.dumps(summaries))

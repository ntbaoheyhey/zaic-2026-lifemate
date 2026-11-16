"""Independently bind and rescore the completed cap1 A152 measurement."""

import base64
import copy
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parents[2]
MAIN = Path('/Users/bao/Documents/ChatGPT/zaic')
KIT = Path('/Users/bao/Downloads/train+public_test')
H = MAIN / 'outputs/handoff/v22'
SNAP = BASE / 'work/c-analysis/v26D-79f4ce96'
sys.path[:0] = [str(SNAP / 'scripts'), str(SNAP / 'src'), str(BASE / 'scripts')]
from v20_score_g0 import collect_panel, rollout_metric
from v22_assets import expand_assets
from v22_measurement import at_budget
from v26_results import checked_collection, bind_public_measurement
from v26_counters import recovery_counts
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


request = load(H / 'D2C.json')['v26_all_cap1_A152_intake']
assert request['time'] == '2026-11-15T04:51:41.135689+07:00'
for field in ['report', 'diagnostic', 'candidate_report', 'control_report']:
    assert sha(MAIN / request[field]) == request[field + '_sha256']
jobs = [request['job'], request['control_job'], 'v26d-f4-a152-all-01']
commit = request['controller_commit']
checks, scores, plans = {}, {}, {}
for job in jobs:
    directory, pre, collection = checked_collection(MAIN, job)
    assert pre['panel'] == 'A152'
    plan = expand_assets(load(directory / 'launch/plan.local.json'), directory / 'shared-assets')
    for name, pin in pre['source_overlay_sha256'].items():
        raw = subprocess.run(['git', 'show', commit + ':' + name], cwd=MAIN,
                             capture_output=True, check=True).stdout
        assert hashlib.sha256(raw).hexdigest() == pin
        assert base64.b64decode(plan['files'][name], validate=True) == raw
    score = load(directory / 'A152.score.json')
    assert score['collection_sha256'] == sha(directory / 'collected/collection.json')
    assert score['spec'] == pre['checkpoint_spec']
    assert score['source_overlay_sha256'] == pre['source_overlay_sha256']
    checks[job] = {'plan_sha256': pre['plan_sha256'],
                  'collection_sha256': score['collection_sha256'],
                  'score_sha256': sha(directory / 'A152.score.json'),
                  'collected_files_verified': len(collection['files_sha256']),
                  'expanded_files_verified': len(plan['files']),
                  'source_overlay_sha256': pre['source_overlay_sha256'],
                  'worker_provenance_matches': True,
                  'reviewed_source_bytes_match': True}
    plans[job], scores[job] = plan, score

candidate, control, prior = [scores[job] for job in jobs]
cap1_spec, cap3_spec = copy.deepcopy(candidate['spec']), copy.deepcopy(prior['spec'])
assert cap1_spec['controller']['max_recovery_calls'] == 1
assert cap3_spec['controller']['max_recovery_calls'] == 3
cap1_spec['controller']['max_recovery_calls'] = 3
assert cap1_spec == cap3_spec
left, right = copy.deepcopy(candidate['spec']), copy.deepcopy(control['spec'])
flags = ['recover_empty_search', 'date_table', 'untranslated_fallback']
assert all(left['controller'][flag] is True for flag in flags)
assert all(right['controller'].get(flag, False) is False for flag in flags)
for spec in [left, right]:
    for field in flags + ['max_recovery_calls']:
        spec['controller'].pop(field, None)
assert left == right

public_directory = MAIN / 'outputs/kaggle' / request['public_job']
public_pre = load(public_directory / 'launch/cpu-preflight.json')
public_plan = load(public_directory / 'launch/plan.local.json')
assert sha(public_directory / 'launch/plan.local.json') == public_pre['plan_sha256']
assert public_pre['panel'] == 'public'
bind_public_measurement(public_pre, candidate, control, checks[jobs[0]]['source_overlay_sha256'])
public_source_checks = []
for shard in [public_plan, public_plan['paired_shard']]:
    expanded = expand_assets(shard, public_directory / 'shared-assets')
    encoded = base64.b64decode(expanded['files']['spec.json'], validate=True)
    assert json.loads(encoded) == candidate['spec']
    assert hashlib.sha256(encoded).hexdigest() == expanded['pins']['spec.json']
    for name, pin in checks[jobs[0]]['source_overlay_sha256'].items():
        assert expanded['pins'][name] == pin
        assert expanded['files'][name] == plans[jobs[0]]['files'][name]
    public_source_checks.append({'index': shard['index'], 'files_verified':len(expanded['files']),
                                 'spec_sha256':expanded['pins']['spec.json']})

train = {row['id']: row for row in read_jsonl(KIT / 'train/train.jsonl')}
runtime, catalog = load_runtime(KIT, 'train'), tools_from_catalog(KIT, 'train')
panels, rescored, ids_by_job = {}, {}, {}
for job in jobs:
    raw = base64.b64decode(plans[job]['files']['g1-evaluation/manifest.json'], validate=True)
    assert hashlib.sha256(raw).hexdigest() == scores[job]['spec']['evaluation_manifest_sha256']
    ids = json.loads(raw)['panels']['A152']
    assert len(ids) == len(set(ids)) == 152
    ids_by_job[job] = ids
    directory = MAIN / 'outputs/kaggle' / job
    paths = [directory / f'collected/p{i}/A152.jsonl' for i in [0, 1]]
    for i, path in enumerate(paths):
        assert [row['id'] for row in read_jsonl(path)] == ids[76*i:76*(i+1)]
        run = load(path.with_suffix('.run.json'))
        assert run['status'] == 'complete' and run['watchdog_seconds'] == 50
    panels[job] = collect_panel(paths, ids)
    assert panels[job]['complete']
    if job == jobs[2]:
        continue
    result = rollout_metric(panels[job], ids, KIT, train, catalog, runtime)
    assert result['details'] == scores[job]['details']['details']
    assert at_budget(result, 50) == scores[job]['at_50']
    assert at_budget(result, 30) == scores[job]['at_30']
    rescored[job] = {'actual_calls_reexecuted_samples':152,
                     'all_per_sample_train_scores_match':True,
                     'at_50':at_budget(result,50), 'at_30':at_budget(result,30)}
assert all(ids == ids_by_job[jobs[0]] for ids in ids_by_job.values())
current, previous = panels[jobs[0]], panels[jobs[2]]
identical_predictions = sum(current['predictions'][sid] == previous['predictions'][sid]
                            for sid in ids_by_job[jobs[0]])
assert identical_predictions == 152
histogram, fired_total, unknown_total, identical_asr = Counter(), 0, 0, 0
for sid in ids_by_job[jobs[0]]:
    trace = current['traces'][sid]
    fired, _, unknown = recovery_counts(trace)
    actual = [e for e in trace['trace'] if 'controller_recovery' in e and isinstance(e.get('executed'), dict)]
    assert fired == len(actual) <= 1
    assert all(e['controller_recovery']['fired'] is True for e in actual)
    histogram[fired] += 1
    fired_total += fired
    unknown_total += unknown
    old = previous['traces'][sid]
    transcript = lambda t: {x['audio']:x['text'] for x in t['asr_segments']}
    identical_asr += transcript(trace) == transcript(old)
assert fired_total == 2 and unknown_total == 0 and identical_asr == 152
assert candidate['at_50']['value'] == prior['at_50']['value']
candidate_values = {x['id']:x['score_with_recorded_timeouts'] for x in candidate['details']['details']}
prior_values = {x['id']:x['score_with_recorded_timeouts'] for x in prior['details']['details']}
assert candidate_values == prior_values
delta = rescored[jobs[0]]['at_50']['value'] - rescored[jobs[1]]['at_50']['value']
assert delta == request['delta'] == -1.0034556087187667
assert delta < -1.0
gate = load(MAIN / request['report'])
assert gate['delta'] == delta and gate['pass'] is False
assert gate['public_plan_sha256'] == public_pre['plan_sha256']
assert not (MAIN / 'outputs/public' / (request['public_job'] + '-public.jsonl')).exists()
report = {
    'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'request_time':request['time'], 'request_key':'v26_all_cap1_A152_intake',
    'status':'GO_BINDING_FAIL_A152_GATE', 'binding_status':'GO', 'A152_gate_status':'FAIL',
    'delivery_eligibility':'BLOCKED_BY_A152_GATE', 'controller_commit':commit,
    'candidate_job':jobs[0], 'control_job':jobs[1], 'prior_cap3_job':jobs[2],
    'measurement_checks':checks, 'independent_A152_reexecution':rescored,
    'candidate_minus_control':delta, 'minimum_delta':-1.0, 'gate_pass':False,
    'cap3_comparison':{'only_setting_changed':'max_recovery_calls3->1',
                       'identical_prediction_rows':identical_predictions,
                       'identical_per_sample_scores':152,'ASR_identical_samples':identical_asr,
                       'recovery_count_histogram':dict(histogram), 'actual_recovery_calls':fired_total,
                       'maximum_actual_recovery_calls_in_one_sample':max(histogram)},
    'public_preflight_binding':{'job':request['public_job'],
                               'plan_sha256':public_pre['plan_sha256'],
                               'both_shards':public_source_checks,
                               'status':'SEALED_PLAN_MATCHES; COMPLETED_PUBLIC_MEASUREMENT_NOT_REVIEWED'},
    'scope':'Exact completed cap1 A152 measurement and sealed public-plan binding only; public output remains pending. No public delivery approval, slot selection, controller refinement, training or public score.',
    'interpretation':'The recovery cap did not change any A152 prediction or score in this measurement. The unchanged exact gate fails; the different30-second timing count is not a score gain at50.',
    'recovery_only_GO_unchanged':True, 'all_flags_cap3_NO_GO_unchanged':True,
    'no_model_or_GPU_or_network':True, 'no_other_lane_changes':True,
    'auditor_script_sha256':sha(Path(__file__)),
}
out=H / 'C/v26d-f4-a152-all-cap1-01-independent-review.json'
with out.open('x') as stream:
    json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({'report':str(out.relative_to(MAIN)), 'sha256':sha(out),
                  'time':report['time'], 'status':report['status'], 'delta':delta,
                  'cap3_comparison':report['cap3_comparison']},indent=2))

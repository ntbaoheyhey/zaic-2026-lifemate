"""Independently bind and replay the G1 runtime reference A152 measurement."""
import base64
import copy
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parents[2]
M = Path('/Users/bao/Documents/ChatGPT/zaic')
H = M / 'outputs/handoff/v22'
KIT = Path('/Users/bao/Downloads/train+public_test')
S = BASE / 'work/c-analysis/v26D-79f4ce96'
sys.path[:0] = [str(S / 'scripts'), str(S / 'src'), str(BASE / 'scripts')]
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

r = load(H / 'D2C.json')['v261_G1_reference_A152_result']
jobs = [r['job'], r['control_job']]
assert sha(M / r['report']) == r['report_sha256']
assert sha(M / r['C_rule_receipt']) == r['C_rule_receipt_sha256']
rule = load(M / r['C_rule_receipt'])
assert rule['status'] == 'GO' and rule['commit'] == r['controller_commit']
train = {x['id']: x for x in read_jsonl(KIT / 'train/train.jsonl')}
runtime, catalog = load_runtime(KIT, 'train'), tools_from_catalog(KIT, 'train')
checks, scores, panels, manifests, rescored = {}, {}, {}, {}, {}
for job in jobs:
    directory, pre, collection = checked_collection(M, job)
    plan = expand_assets(load(directory / 'launch/plan.local.json'), directory / 'shared-assets')
    for name, pin in pre['source_overlay_sha256'].items():
        raw = subprocess.check_output(['git', 'show', r['controller_commit'] + ':' + name], cwd=M)
        assert hashlib.sha256(raw).hexdigest() == pin
        assert base64.b64decode(plan['files'][name], validate=True) == raw
    score = load(directory / 'A152.score.json')
    assert score['spec'] == pre['checkpoint_spec']
    assert score['source_overlay_sha256'] == pre['source_overlay_sha256']
    assert score['collection_sha256'] == sha(directory / 'collected/collection.json')
    raw = base64.b64decode(plan['files']['g1-evaluation/manifest.json'], validate=True)
    assert hashlib.sha256(raw).hexdigest() == score['spec']['evaluation_manifest_sha256']
    ids = json.loads(raw)['panels']['A152']
    assert len(ids) == len(set(ids)) == 152 and set(ids) <= train.keys()
    paths = [directory / f'collected/p{i}/A152.jsonl' for i in (0, 1)]
    for i, path in enumerate(paths):
        assert [x['id'] for x in read_jsonl(path)] == ids[i * 76:(i + 1) * 76]
        run = load(path.with_suffix('.run.json'))
        assert run['status'] == 'complete' and run['watchdog_seconds'] == 50
    panel = collect_panel(paths, ids)
    assert panel['complete']
    result = rollout_metric(panel, ids, KIT, train, catalog, runtime)
    assert result['details'] == score['details']['details']
    assert at_budget(result, 50) == score['at_50']
    assert at_budget(result, 30) == score['at_30']
    rescored[job] = {'actual_calls_reexecuted_samples': 152, 'at_50': at_budget(result, 50), 'at_30': at_budget(result, 30), 'all_per_sample_train_scores_match': True}
    checks[job] = {'controller_commit': r['controller_commit'], 'plan_sha256': pre['plan_sha256'], 'collection_sha256': score['collection_sha256'], 'score_sha256': sha(directory / 'A152.score.json'), 'source_overlay_sha256': pre['source_overlay_sha256'], 'collected_files_verified': len(collection['files_sha256']), 'expanded_files_verified': len(plan['files'])}
    scores[job], panels[job], manifests[job] = score, panel, ids
assert manifests[jobs[0]] == manifests[jobs[1]]
flags = ['recover_empty_search', 'date_table', 'untranslated_fallback']
left, right = [copy.deepcopy(scores[j]['spec']) for j in jobs]
assert tuple(left['controller'][k] for k in flags) == (True, True, False)
assert left['controller']['max_recovery_calls'] == 3
assert all(not right['controller'].get(k, False) for k in flags)
for spec in (left, right):
    for key in flags + ['max_recovery_calls']:
        spec['controller'].pop(key, None)
assert left == right
assert checks[jobs[0]]['source_overlay_sha256'] == checks[jobs[1]]['source_overlay_sha256']
hist, unknown = {}, 0
for trace in panels[jobs[0]]['traces'].values():
    fired, nonempty, missing = recovery_counts(trace)
    assert fired <= 3
    unknown += missing
    hist[str(fired)] = hist.get(str(fired), 0) + 1
assert unknown == 0
delta = rescored[jobs[0]]['at_50']['value'] - rescored[jobs[1]]['at_50']['value']
assert delta == r['A152_delta'] == -1.0034556087187667
assert delta < -1.0 and r['A152_gate_pass'] is False
assert checks[jobs[0]]['collection_sha256'] == r['collection_sha256']
public_directory = M / 'outputs/kaggle' / r['public_job']
public_pre = load(public_directory / 'launch/cpu-preflight.json')
assert sha(public_directory / 'launch/plan.local.json') == public_pre['plan_sha256']
bind_public_measurement(public_pre, scores[jobs[0]], scores[jobs[1]], checks[jobs[0]]['source_overlay_sha256'])
prior_path = H / 'C/v261D-pending-public-prereview.json'
prior = next(x for x in load(prior_path)['rows'] if x['job'] == r['public_job'])
assert prior['plan_sha256'] == public_pre['plan_sha256']
assert prior['paired_A152_plan_sha256'] == checks[jobs[0]]['plan_sha256']
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
deadline = datetime.fromisoformat(r['time']) + timedelta(minutes=15)
report = {
    'time': now.isoformat(), 'request_time': r['time'], 'deadline': deadline.isoformat(), 'within_deadline': now <= deadline,
    'status': 'NO_GO_DELIVERY_EXACT_A152_GATE_FAILURE', 'binding_status': 'GO', 'A152_gate_status': 'FAIL',
    'candidate_job': jobs[0], 'control_job': jobs[1], 'controller_commit': r['controller_commit'],
    'measurement_checks': checks, 'independent_A152_reexecution': rescored, 'actual_calls_reexecuted_samples': 304,
    'unrounded_delta': delta, 'minimum_delta': -1.0, 'actual_recovery_count_histogram': hist, 'unknown_recovery_execution_count': unknown,
    'public_job': r['public_job'], 'public_plan_sha256': public_pre['plan_sha256'],
    'public_result_available': (public_directory / 'collected/collection.json').exists(),
    'delivery_GO': False, 'G1_candidates_judged': False,
    'scope': 'Exact original-source F4 recovery+date cap3 and all-off control: 304 train ToolEnv samples independently replayed. Bindings and per-sample scores match. Unrounded A152 drop exceeds 1.0, so this reference is NO-GO for delivery. A running public reference can still supply descriptive runtime comparisons. This does not reject any G1 candidate, change its data GO, or select final controller flags.',
    'no_model_GPU_network': True, 'auditor_sha256': sha(Path(__file__)),
}
out = H / 'C/v261D-G1-reference-A152-independent-review.json'
with out.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
entry = {key: report[key] for key in ['time', 'request_time', 'deadline', 'within_deadline', 'status', 'binding_status', 'A152_gate_status', 'candidate_job', 'control_job', 'controller_commit', 'actual_calls_reexecuted_samples', 'unrounded_delta', 'delivery_GO', 'G1_candidates_judged', 'scope']}
entry.update(report=str(out.relative_to(M)), report_sha256=sha(out))
for name in ('C2D', 'C2A'):
    path = H / (name + '.json')
    with path.with_suffix('.json.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        bus = load(path)
        bus['v261_G1_reference_A152_review'] = entry
        bus['updated_at'] = report['time']
        with tempfile.NamedTemporaryFile('w', dir=path.parent, prefix=path.name + '.', delete=False) as stream:
            json.dump(bus, stream, indent=2)
            stream.write('\n')
            temporary = stream.name
        os.replace(temporary, path)
print(json.dumps(entry, indent=2))

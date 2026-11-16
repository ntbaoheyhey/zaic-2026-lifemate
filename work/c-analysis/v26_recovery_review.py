"""Independent local audit of D's recovery-only measurement; no inference."""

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
import v26_counters as c
from v20_score_g0 import collect_panel, rollout_metric
from v22_assets import expand_assets
from v22_measurement import at_budget
from v26_results import checked_collection, bind_public_measurement, delivery_gates
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write('\n')


def relative(path):
    return str(path.relative_to(MAIN))


hardware_source = load(H / 'D2C.json')['v26_public_hardware_receipts']
hardware_checks = []
for item in hardware_source['jobs']:
    path = MAIN / item['receipt']
    assert sha(path) == item['receipt_sha256']
    raw = load(path)
    meta = raw['metadata']
    launch = path.parent
    kernel = load(launch / 'kernel/kernel-metadata.json')
    pushed = load(launch / 'push-result.json')
    assert raw['job'] == item['job']
    assert raw['kernel_ref'] == meta['ref'] == kernel['id']
    assert pushed['ref'] == '/code/' + meta['ref']
    assert str(meta['id']) == str(pushed['kernelId'])
    assert meta['currentVersionNumber'] == raw['notebook_version'] == pushed['versionNumber'] == 1
    assert meta['machineShape'] == 'NvidiaTeslaT4'
    assert meta['isPrivate'] is True and meta['enableGpu'] is True
    for remote_key, local_key in [('datasetDataSources','dataset_sources'), ('kernelDataSources','kernel_sources'), ('competitionDataSources','competition_sources'), ('modelDataSources','model_sources')]:
        assert set(meta[remote_key]) == set(kernel.get(local_key, []))
    collection_path = launch.parent / 'collected/collection.json'
    if collection_path.exists():
        collection = load(collection_path)
        assert collection['job'] == item['job']
        assert collection['notebook_version'] == 1
        assert collection['kernel_slug'] == meta['ref']
    hardware_checks.append({'job':item['job'], 'receipt':item['receipt'], 'receipt_sha256':sha(path), 'machine_shape':meta['machineShape'], 'notebook_version':1, 'exact_job_and_version_match':True, 'exact_attachments_match':True, 'completed_collection_version_checked':collection_path.exists()})
hardware_path = H / 'C/v26D-public-hardware-independent-review.json'
save(hardware_path, {'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'status':'GO_HARDWARE_ATTRIBUTION', 'request_time':hardware_source['time'], 'checks':hardware_checks, 'raw_private_receipts_not_copied':True, 'scope':'Hardware/job/version and attachment metadata only. Running cap1 has no completed measurement or delivery verdict. All-flags cap3 delivery NO-GO remains unchanged.'})

req = load(H / 'D2C.json')['v26_recovery_public_counter_intake']
assert req['time'] == '2026-11-15T04:21:51.361732+07:00'
stage = MAIN / 'work/v26d/public/v26d-f4-public-recovery-03'
reported = load(stage / 'counters.json')
reported_base = load(stage / 'baseline-counters.json')
counter_path = H / 'C/v26d-f4-public-recovery-03-counters.json'
base_path = H / 'C/v26d-f4-public-recovery-03-baseline-counters.json'
own, own_base = load(counter_path), load(base_path)
assert own['counters'] == reported['counters']
assert own_base['counters'] == reported_base['counters']
assert sha(MAIN / req['ready_receipt']) == req['ready_receipt_sha256']
ready = load(MAIN / req['ready_receipt'])
assert sha(MAIN / ready['counters_report']) == ready['counters_report_sha256']
assert sha(MAIN / req['file']) == req['sha256'] == ready['sha256']
assert own['counters'] == ready['counters']
assert sha(stage / 'public.jsonl') == own['sha256'] == reported['sha256']
for field in ['script_sha256', 'catalog_sha256', 'seen_catalog_sha256', 'public_input_sha256']:
    assert own[field] == reported[field] == own_base[field] == reported_base[field]

commit = req['controller_commit']
jobs = ['v26d-f4-public-recovery-03', 'v26d-f4-a152-recovery-03', 'v26d-f4-a152-off-01']
checks, specs, sealed_plans = {}, {}, {}
for job in jobs:
    directory, pre, collection = checked_collection(MAIN, job)
    plan = load(directory / 'launch/plan.local.json')
    expanded = expand_assets(plan, directory / 'shared-assets')
    sources = pre['source_overlay_sha256']
    for name, pin in sources.items():
        approved = subprocess.run(['git', 'show', commit + ':' + name], cwd=MAIN,
                                  check=True, capture_output=True).stdout
        assert hashlib.sha256(approved).hexdigest() == pin
        assert base64.b64decode(expanded['files'][name], validate=True) == approved
    spec = pre['checkpoint_spec']
    specs[job] = spec
    sealed_plans[job] = expanded
    checks[job] = {
        'plan_sha256': sha(directory / 'launch/plan.local.json'),
        'collection_sha256': sha(directory / 'collected/collection.json'),
        'preflight_sha256': sha(directory / 'launch/cpu-preflight.json'),
        'collected_files_verified': len(collection['files_sha256']),
        'expanded_input_files_verified': len(expanded['files']),
        'source_overlay_sha256': sources,
        'source_bytes_match_reviewed_commit': True,
        'worker_provenance_verified': True,
        'controller': spec['controller'],
    }
    if pre['panel'] == 'public':
        public_pre = pre
        for index in [0, 1]:
            run = load(directory / f'collected/p{index}/public.run.json')
            assert run['status'] == 'complete' and run['samples'] == 317
            assert run['index'] == index and run['count'] == 2
            assert run['watchdog_seconds'] == run['controller_seconds'] == 50
            assert run['batch_all_sample_clips'] is True

raw_train = {r['id']: r for r in read_jsonl(KIT / 'train/train.jsonl')}
runtime, catalog = load_runtime(KIT, 'train'), tools_from_catalog(KIT, 'train')
rescored, score_records, panel_ids = {}, {}, []
for job in jobs[1:]:
    directory = MAIN / 'outputs/kaggle' / job
    plan = sealed_plans[job]
    manifest_raw = base64.b64decode(plan['files']['g1-evaluation/manifest.json'], validate=True)
    assert hashlib.sha256(manifest_raw).hexdigest() == specs[job]['evaluation_manifest_sha256']
    ids = json.loads(manifest_raw)['panels']['A152']
    assert len(ids) == len(set(ids)) == 152
    panel_ids.append(ids)
    paths = [directory / f'collected/p{i}/A152.jsonl' for i in [0, 1]]
    for i, path in enumerate(paths):
        assert [r['id'] for r in read_jsonl(path)] == ids[76 * i:76 * (i + 1)]
        run = load(path.with_suffix('.run.json'))
        assert run['samples'] == 76 and run['status'] == 'complete'
        assert run['watchdog_seconds'] == 50
    scored = rollout_metric(collect_panel(paths, ids), ids, KIT, raw_train, catalog, runtime)
    retained = load(directory / 'A152.score.json')
    assert retained['spec'] == specs[job]
    assert retained['collection_sha256'] == checks[job]['collection_sha256']
    assert retained['source_overlay_sha256'] == checks[job]['source_overlay_sha256']
    assert scored['complete'] and len(scored['details']) == 152
    assert scored['details'] == retained['details']['details']
    for budget in [30, 50]:
        assert at_budget(scored, budget) == retained[f'at_{budget}']
    score_records[job] = retained
    rescored[job] = {
        'score_report_sha256': sha(directory / 'A152.score.json'),
        'actual_calls_reexecuted': 152,
        'all_per_sample_train_scores_match': True,
        'at_50': at_budget(scored, 50),
        'at_30': at_budget(scored, 30),
    }
assert panel_ids[0] == panel_ids[1]
candidate, control = [score_records[job] for job in jobs[1:]]
bind_public_measurement(public_pre, candidate, control, checks[jobs[0]]['source_overlay_sha256'])
left, right = copy.deepcopy(candidate['spec']), copy.deepcopy(control['spec'])
allowed = ['recover_empty_search', 'date_table', 'untranslated_fallback', 'max_recovery_calls']
for spec in [left, right]:
    for key in allowed:
        spec['controller'].pop(key, None)
assert left == right
assert candidate['spec']['controller']['recover_empty_search'] is True
assert all(candidate['spec']['controller'][flag] is False for flag in allowed[1:3])
assert candidate['spec']['controller']['max_recovery_calls'] == 3
assert all(control['spec']['controller'].get(flag, False) is False for flag in allowed[:3])
review = load(H / 'C2D.json')['rule_review']
gates = delivery_gates(own['counters'], own_base['counters'], candidate, control, review, commit)
retained_gates = load(stage / 'delivery-gates.json')
assert all(retained_gates[k] == v for k, v in gates.items())
binding = retained_gates['measurement_binding']
assert [binding[k] for k in ['public_job', 'candidate_job', 'control_job']] == jobs
assert binding['public_plan_sha256'] == checks[jobs[0]]['plan_sha256']
assert binding['candidate_collection_sha256'] == checks[jobs[1]]['collection_sha256']
assert binding['control_collection_sha256'] == checks[jobs[2]]['collection_sha256']
assert binding['controller_commit'] == commit
assert binding['source_overlay_sha256'] == checks[jobs[0]]['source_overlay_sha256']

public_rows = c.read_rows([stage / 'public.jsonl'])
sample_rows = c.read_rows([KIT / 'public_test/public_test.jsonl'])
assert list(public_rows) == list(sample_rows)
collected_rows = c.read_rows([MAIN / f'outputs/kaggle/{jobs[0]}/collected/p{i}/public.jsonl' for i in [0, 1]])
assert list(public_rows) == list(collected_rows)
assert all(public_rows[k]['tool_calls'] == collected_rows[k]['tool_calls'] for k in public_rows)
validation = subprocess.run([sys.executable, '-m', 'zaic_tools', '--split', 'public_test',
                             '--root', str(KIT), '--validate', str(stage / 'public.jsonl')],
                            cwd=KIT / 'public_test', capture_output=True, text=True)
assert validation.returncode == 0, validation.stdout + validation.stderr
validator_log = H / 'C/analysis-public/v26d-f4-public-recovery-03-kit.log'
if validator_log.exists():
    assert validator_log.read_text() == validation.stdout + validation.stderr
else:
    with validator_log.open('x') as stream:
        stream.write(validation.stdout + validation.stderr)

public_catalog = load(KIT / 'public_test/public_test_tools_catalog.json')
tools, keywords = c.catalog_tools(public_catalog), c.app_keywords(public_catalog)
per_arm, aggregate = {}, {}
for label, report in [('candidate', own), ('baseline', own_base)]:
    predictions = c.read_rows([MAIN / report['file']])
    traces = c.read_rows([MAIN / item['path'] for item in report['traces']])
    totals, rows = Counter(), []
    for ordinal, (sid, pred) in enumerate(predictions.items(), 1):
        trace = traces[sid]
        text, missing = c.request_history_text(sample_rows[sid], trace)
        assert not missing
        prior_empty = False
        counts = Counter()
        for event in c.executed(trace):
            spec = tools[event['executed']['name']]
            if spec['kind'] == 'write':
                unmentioned = not any(c.contains(text, phrase) for phrase in keywords[spec['app']])
                category = ('both' if prior_empty else 'unmentioned_only') if unmentioned else ('after_empty_only' if prior_empty else 'neither')
                counts[category] += 1
                counts['proxy'] += unmentioned or prior_empty
                counts['writes'] += 1
            prior_empty |= c.empty_read(event, tools)
        fired, nonempty, unknown = c.recovery_counts(trace)
        assert unknown == 0
        slow = trace['elapsed_seconds'] > 27.5
        totals.update(counts)
        totals['slow_with_recovery'] += slow and fired > 0
        totals['slow_without_recovery'] += slow and fired == 0
        totals['samples_with_more_than_one_recovery'] += fired > 1
        rows.append({'row': ordinal, 'counts': dict(counts), 'recovery_calls': fired,
                     'recovery_nonempty': nonempty, 'slow': slow})
    assert totals['proxy'] == report['counters']['spurious_write_proxy']
    assert totals['writes'] == report['counters']['write_calls']
    assert totals['unmentioned_only'] + totals['both'] == report['counters']['write_app_unmentioned']
    assert totals['after_empty_only'] + totals['both'] == report['counters']['write_after_empty_read']
    per_arm[label] = {'rows': rows, 'asr': {sid: {seg['audio']: seg['text'] for seg in t['asr_segments']} for sid, t in traces.items()}}
    aggregate[label] = dict(totals)
assert per_arm['candidate']['asr'] == per_arm['baseline']['asr']
for value in per_arm.values():
    value.pop('asr')
row_evidence = H / 'C/analysis-public/v26d-f4-public-recovery-03-proxy-rows.json'
save(row_evidence, {'scope': 'Label-free counts and row ordinals only; no public wording or correctness labels.', **per_arm})
delta = {k: aggregate['candidate'].get(k, 0) - aggregate['baseline'].get(k, 0)
         for k in sorted(set(aggregate['candidate']) | set(aggregate['baseline']))}
assert delta['proxy'] == 28
assert sha(MAIN / req['file']) == sha(stage / 'public.jsonl')
assert gates['pass'] is True and gates['A152_delta'] == 0.23923444976074393
assert gates['T4_over27_5_delta'] == 7
assert sha(MAIN / ready['validation']) == ready['validation_sha256']
assert load(MAIN / ready['validation'])['sha256'] == req['sha256']

report = {
    'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'request_time': req['time'],
    'request_key': 'v26_recovery_public_counter_intake',
    'status': 'GO',
    'binding_status': 'GO', 'delivery_status': 'GO', 'upload_performed': False,
    'scope': 'Exact recovery-only file, measurement binding and specified delivery gates only; no frozen-controller, GPU, Docker, slot-selection or public-score approval.',
    'public_file': own['file'], 'public_sha256': own['sha256'],
    'controller_commit': commit,
    'counter_report': relative(counter_path), 'counter_report_sha256': sha(counter_path),
    'baseline_report': relative(base_path), 'baseline_report_sha256': sha(base_path),
    'all_counter_fields_match_D': True,
    'counters': own['counters'], 'baseline_counters': own_base['counters'],
    'exact_measurement_checks': checks,
    'A152_independent_reexecution': rescored,
    'configuration_binding': 'Exact public/candidate equality; candidate/control differ only in approved flags; all source overlays match reviewed commit.',
    'delivery_gates': gates,
    'kit_validator': {'exit_code': validation.returncode, 'samples': 634,
                      'log': relative(validator_log), 'log_sha256': sha(validator_log)},
    'spurious_proxy_inspection': {'counts': aggregate, 'candidate_minus_baseline': delta,
                                'ASR_identical_samples': 634,
                                'row_evidence': relative(row_evidence), 'row_evidence_sha256': sha(row_evidence),
                                'flag_to': ['A', 'D'], 'is_delivery_gate': False,
                                'interpretation': 'Lexical warning only. Correlated all-flags changes do not identify causal effects, incorrect actions, or a public score.'},
    'format_status_caveat': 'The exact file passes the specified delivery gates. No portal upload, slot reassignment, final flags or public score is inferred.',
    'hardware_scope': 'Raw version1 metadata independently binds NvidiaTeslaT4 to the sealed launch; elapsed values are independently recounted, not a new GPU benchmark.',
    'hardware_review': relative(hardware_path), 'hardware_review_sha256': sha(hardware_path),
    'cap1_scope': 'Separate all-flags cap1 measurements remain pending; the reviewed all-flags cap3 NO-GO is unchanged.',
    'no_model_loaded': True, 'no_gpu_or_network': True, 'no_other_lane_files_changed': True,
    'auditor_script_sha256': sha(Path(__file__)),
}
out = H / 'C/v26d-f4-public-recovery-03-independent-review.json'
save(out, report)
print(json.dumps({'report': relative(out), 'sha256': sha(out), 'time': report['time'],
                  'status': report['status'], 'delivery_gates': gates,
                  'proxy': report['spurious_proxy_inspection']}, indent=2))

"""Re-derive the exact F5 parent information file named by v27.9 section P."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from measure_public import HERE, ROOT, load, raw, sha
from public_policy import delivery_reasons

JOB = 'v26d-f5-public-recovery-date-v27-01'


def reference_a152(spec, source, stage):
    job = 'v26d-f5-a152-recovery-date-v27-01'
    directory, pre, collection = raw.checked_parent(ROOT, job)
    assert spec == pre['checkpoint_spec'] and source == pre['source_overlay_sha256']
    for training in ('v26a-g1d-final-01', 'v26a-g1g-final-01'):
        initializer = load(ROOT / 'outputs/kaggle' / training / 'launch/plan.local.json')['init_spec']
        for key in ('job', 'adapter_sha256', 'checkpoint_record_sha256', 'asr_sha256',
                    'base_sha256', 'evaluation_manifest_sha256', 'alpha'):
            assert initializer[key] == spec[key]
    evaluation = ROOT / 'work/v27/checker/evaluation/manifest.json'
    assert sha(evaluation) == spec['evaluation_manifest_sha256']
    ids = load(evaluation)['panels']['A152']
    paths = [directory / f'collected/p{i}/A152.jsonl' for i in (0, 1)]
    for i, path in enumerate(paths):
        assert [row['id'] for row in raw.read_jsonl(path)] == ids[i * 76:(i + 1) * 76]
        run = load(path.with_suffix('.run.json'))
        assert run['status'] == 'complete' and run['samples'] == 76 and run['watchdog_seconds'] == 50
    panel = raw.collect_panel(paths, ids)
    assert panel['complete']
    metric = raw.rollout_metric(panel, ids, raw.data,
        {row['id']: row for row in raw.read_jsonl(raw.data / 'train/train.jsonl')},
        raw.tools_from_catalog(raw.data, 'train'), raw.load_runtime(raw.data, 'train'))
    assert metric['complete'] and len(metric['details']) == 152
    value = raw.at_budget(metric, 50)
    raw.atomic_json(stage / 'reference-a152.json', {'job': job, 'spec': spec, 'at_50': value})
    return {'status': 'MEASURED', 'job': job, 'parent_job': job, 'reference_is_self': True,
        'value': value['value'], 'parent_value': value['value'], 'delta': 0.0,
        'basis': 'The explicitly requested F5 baseline itself; delta0 is an identity, not an improvement.',
        'raw_child_and_parent_reexecuted': True, 'raw_report_sha256': sha(stage / 'reference-a152.json'),
        'collection_sha256': sha(directory / 'collected/collection.json'),
        'plan_sha256': sha(directory / 'launch/plan.local.json'),
        'collected_job': collection['job']}


def main(checker=False):
    plan, _, spec, col = raw.public_evidence(ROOT, JOB, g1=False)
    claim = next(c for c in load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == JOB)
    collection = load(col / 'collection.json')
    assert claim['status'] == 'done' and claim['kernel_slug'] == collection['kernel_slug']
    assert claim['notebook_version'] == collection['notebook_version'] == 1
    push = load(col.parent / 'launch/push-result.json')
    assert push['versionNumber'] == 1 and push['ref'].removeprefix('/code/') == claim['kernel_slug']
    assert not any(push.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    commit = '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
    source = {name: hashlib.sha256(subprocess.check_output(['git', 'show', commit + ':' + name], cwd=ROOT)).hexdigest()
              for name in raw.OVERLAYS}
    assert all(plan['pins'][name] == pin for name, pin in source.items())
    review = ROOT / 'outputs/handoff/v22/C/v26D-D1-independent-review.json'
    assert raw.controller_review(ROOT, commit, review, sha(review))[0]['status'] == 'GO'
    flags = spec['controller']
    assert flags['recover_empty_search'] is True and flags['date_table'] is True
    assert flags['untranslated_fallback'] is False and flags['max_recovery_calls'] == 3
    assert spec['alpha'] == 1 and spec['job'] == 'v22a-f5-seg02-r02'
    base = HERE / 'public' / JOB / 'r01'
    stage = base / ('checker' if checker else 'producer')
    assert not stage.exists()
    stage.mkdir(parents=True)
    output = stage / 'public.jsonl'
    validation = raw.assemble(raw.data, [col / 'p0', col / 'p1'], output)
    assert validation['samples'] == 634 and validation['kit_validation_exit'] == 0
    produced = base / 'producer/public.jsonl'
    if checker:
        assert output.read_bytes() == produced.read_bytes()
    traces = [col / f'p{i}/public.traces.jsonl' for i in (0, 1)]
    samples = raw.read_rows([raw.data / 'public_test/public_test.jsonl'])
    catalog = load(raw.data / 'public_test/public_test_tools_catalog.json')
    seen = {app['id'] for app in load(raw.data / 'train/train_tools_catalog.json')['apps']}
    predictions = raw.read_rows([output])
    counts = raw.summarize(predictions, raw.read_rows(traces), samples, catalog, seen,
                           raw.reference_predictions(traces), 't4')[0]
    identities = []
    for item in raw.all_scored():
        other = raw.read_rows([ROOT / item['file']])
        assert set(other) == set(predictions) and len(other) == 634
        assert all(isinstance(other[key].get('state_hash'), str) and other[key]['state_hash'] for key in other)
        identical = sum(other[key]['state_hash'] == predictions[key]['state_hash'] for key in other)
        identities.append({**item, 'samples': 634, 'identical_final_states': identical,
                           'identity_pct': identical * 100 / 634})
    a152 = reference_a152(spec, source, stage)
    reasons = delivery_reasons(a152, identities)
    report = {'time': raw.now(), 'job': JOB, 'status': 'GO' if checker else 'PRODUCED',
        'verdict': 'GO' if checker else None, 'delivery_verdict': ('NO-GO' if reasons else 'GO') if checker else 'AWAIT_CHECKER',
        'delivery_reasons': reasons, 'delivery_policy': 'v27.9 section P',
        'scope': 'Exact user-requested F5 parent information file; no promotion or shipping approval.',
        'line': 'F5 parent under the same recovery/date flags',
        'file': str(produced.relative_to(ROOT)), 'sha256': sha(output), 'kit_validation': validation,
        'source_commit': commit, 'source_sha256': source, 'spec': spec,
        'collection_sha256': sha(col / 'collection.json'), 'plan_sha256': sha(col.parent / 'launch/plan.local.json'),
        'counters': counts, 'A152': a152, 'scored_identity_comparisons': identities,
        'max_scored_identity_pct': max(row['identity_pct'] for row in identities),
        'producer_metrics_read': False, 'separate_checker': checker, 'ship_approval': False,
        'measurement_source': str(Path(__file__).relative_to(ROOT)),
        'measurement_source_sha256': sha(Path(__file__)), 'policy_source_sha256': sha(HERE / 'public_policy.py'),
        'public_score': None, 'upload_performed': False}
    target = ROOT / 'outputs/handoff/v22/C' / f'v27C-{JOB}-delivery-v279-r01.json' if checker else stage / 'measurement.json'
    assert not target.exists()
    raw.atomic_json(target, report)
    print(json.dumps({key: report[key] for key in ('job', 'verdict', 'delivery_verdict', 'sha256', 'max_scored_identity_pct', 'A152')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checker', action='store_true')
    main(parser.parse_args().checker)

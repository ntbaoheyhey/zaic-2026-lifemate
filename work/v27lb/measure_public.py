"""Produce or separately rederive a public measurement under v27.9 section P."""
import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
helper_spec = importlib.util.spec_from_file_location('historical_public_raw', ROOT / 'work/v27/measure-final-public.py')
raw = importlib.util.module_from_spec(helper_spec)
helper_spec.loader.exec_module(raw)
from public_policy import delivery_reasons
from v26a_public import checkpoint_evidence, passed_pilot_checkpoint
from v26a_score import checked_collection

load, sha = raw.load, raw.sha


def pilot_fallback(plan, spec, stage):
    checkpoint = plan['g1_checkpoint']
    assert checkpoint['mode'] == 'pilot', 'Fallback currently binds exact pilot outputs only'
    training_job = checkpoint['job']
    directory = ROOT / 'outputs/kaggle' / training_job
    training = load(directory / 'launch/plan.local.json')
    parent_job = checkpoint['pilot_gate']['parent_job']
    parent, child = stage / 'parent-pilot-raw.json', stage / 'child-pilot-raw.json'
    evaluation = ROOT / 'work/v27/checker/evaluation'
    raw.score(ROOT, parent_job, raw.data, evaluation, parent)
    raw.score(ROOT, training_job, raw.data, evaluation, child, parent_score=parent)
    gate = passed_pilot_checkpoint(ROOT, training, child, parent)
    collection = checked_collection(directory / 'collected', training_job)
    pilot_spec, binding = checkpoint_evidence(training, directory / 'collected', collection, verified_gate=gate)
    assert all(checkpoint[k] == v for k, v in binding.items())
    assert {k: v for k, v in spec.items() if k != 'controller'} == {
        k: v for k, v in pilot_spec.items() if k != 'controller'}
    assert gate['verdict'] == 'PASS'
    return {'status': 'PILOT_PASS', 'job': training_job, 'parent_job': parent_job,
            'value': gate['value'], 'parent_value': gate['parent_value'],
            'delta': gate['value'] - gate['parent_value'], 'pilot_gate': gate['verdict'],
            'matched_recovery_date_A152_pending': True,
            'basis': 'Exact earlier date-only pilot PASS permitted by v27.9 section P',
            'raw_child_and_parent_reexecuted': True,
            'child_report_sha256': sha(child), 'parent_report_sha256': sha(parent),
            'checkpoint_binding': binding}


def measure(job, checker=False, attempt=1):
    assert re.fullmatch(r'v26a-(?:g1[a-g]-(?:final|first|c1440)|soup-g1[a-g]-(?:g1[a-g]|first-final))-public-0[12]', job)
    learn = ROOT / 'research/lifemate/v27-LEARN-B.md'
    assert '2026-11-15T22:10:47+0700' in learn.read_text()
    plan, _, spec, col = raw.public_evidence(ROOT, job, g1=True)
    claim = next(c for c in load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
    collection = load(col / 'collection.json')
    assert claim['status'] == 'done' and claim['kernel_slug'] == collection['kernel_slug']
    assert claim['notebook_version'] == collection['notebook_version'] == 1
    launch = col.parent / 'launch'
    push = load(launch / 'push-result.json')
    assert push['versionNumber'] == 1 and push['ref'].removeprefix('/code/') == claim['kernel_slug']
    assert not any(push.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    metadata = next(p for p in (launch / 'remote-metadata-v1.json', launch / 'attachment.private.json') if p.exists())
    assert 'NvidiaTeslaT4' in metadata.read_text()
    commit = '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
    source = {name: hashlib.sha256(subprocess.check_output(['git', 'show', commit + ':' + name], cwd=ROOT)).hexdigest()
              for name in raw.OVERLAYS}
    assert all(plan['pins'][name] == pin for name, pin in source.items())
    review = ROOT / 'outputs/handoff/v22/C/v26D-D1-independent-review.json'
    assert raw.controller_review(ROOT, commit, review, sha(review))[0]['status'] == 'GO'
    assert spec['alpha'] == 1 and spec['controller']['recover_empty_search'] is True
    assert spec['controller']['date_table'] is True and spec['controller']['untranslated_fallback'] is False
    assert spec['controller']['max_recovery_calls'] == 3
    base = HERE / 'public' / job / f'r{attempt:02d}'
    stage = base / ('checker' if checker else 'producer')
    assert not stage.exists(), 'Preserve prior measurements; use a diagnosed new attempt'
    stage.mkdir(parents=True)
    output = stage / 'public.jsonl'
    validation = raw.assemble(raw.data, [col / 'p0', col / 'p1'], output)
    assert validation['samples'] == 634 and validation['kit_validation_exit'] == 0
    produced = base / 'producer/public.jsonl'
    if checker:
        assert output.read_bytes() == produced.read_bytes()
    samples = raw.read_rows([raw.data / 'public_test/public_test.jsonl'])
    catalog = load(raw.data / 'public_test/public_test_tools_catalog.json')
    seen = {a['id'] for a in load(raw.data / 'train/train_tools_catalog.json')['apps']}
    traces = [col / f'p{i}/public.traces.jsonl' for i in (0, 1)]
    predictions = raw.read_rows([output])
    counts = raw.summarize(predictions, raw.read_rows(traces), samples, catalog, seen,
                           raw.reference_predictions(traces), 't4')[0]
    f5_init = bool(re.search(r'g1[dg]', job))
    reference_job = 'v26a-g1d-first-public-01' if f5_init else 'v26a-g1a-mid-public-01'
    rp, _, rs, rc = raw.public_evidence(ROOT, reference_job, g1=True)
    assert all(plan['pins'][name] == rp['pins'][name] for name in raw.OVERLAYS)
    assert all(spec[k] == rs[k] for k in ('alpha', 'controller', 'asr_sha256', 'base_sha256'))
    reference_score = load(ROOT / 'outputs/public' / (reference_job + '.score.json'))
    reference_file = ROOT / reference_score['file']
    assert sha(reference_file) == reference_score['sha256']
    reference_traces = [rc / f'p{i}/public.traces.jsonl' for i in (0, 1)]
    reference_counts = raw.summarize(raw.read_rows([reference_file]), raw.read_rows(reference_traces),
        samples, catalog, seen, raw.reference_predictions(reference_traces), 't4')[0]
    identities = []
    for item in raw.all_scored():
        other = raw.read_rows([ROOT / item['file']])
        assert set(other) == set(predictions) and len(other) == 634
        assert all(isinstance(other[k].get('state_hash'), str) and other[k]['state_hash'] for k in other)
        identical = sum(predictions[k]['state_hash'] == other[k]['state_hash'] for k in other)
        identities.append({**item, 'samples': 634, 'identical_final_states': identical,
                           'identity_pct': identical * 100 / 634})
    a152 = raw.raw_a152(job.replace('-public-', '-a152-'), job, stage)
    if a152['status'] == 'PENDING':
        a152 = pilot_fallback(plan, spec, stage)
    reasons = delivery_reasons(a152, identities)
    report = {'time': raw.now(), 'job': job, 'status': 'GO' if checker else 'PRODUCED',
        'verdict': 'GO' if checker else None, 'scope': 'Raw binding and public handoff; no ship approval',
        'delivery_verdict': ('NO-GO' if reasons else 'GO') if checker else 'AWAIT_CHECKER',
        'delivery_reasons': reasons, 'delivery_policy': 'v27.9 section P',
        'decision_value': 'F5 checkpoint/soup evidence for scoring by Monday17:30; MODEL freeze18:00',
        'line': 'F5-init G1' if f5_init else 'F4-init G1',
        'file': str(produced.relative_to(ROOT)), 'sha256': sha(output), 'kit_validation': validation,
        'source_commit': commit, 'source_sha256': source, 'spec': spec, 'checkpoint': plan['g1_checkpoint'],
        'collection_sha256': sha(col / 'collection.json'), 'plan_sha256': sha(launch / 'plan.local.json'),
        'raw_metadata_sha256': sha(metadata), 'counters': counts, 'reference_job': reference_job,
        'reference_counters': reference_counts, 'reference_score': reference_score['public_score'],
        'identity_metric': 'Final state_hash equality by ID; no public correctness labels/environment reads',
        'scored_identity_comparisons': identities,
        'max_scored_identity_pct': max(r['identity_pct'] for r in identities),
        'A152': a152, 'producer_metrics_read': False, 'separate_checker': checker,
        'timing_is_delivery_gate': False, 'ship_approval': False, 'public_score': None,
        'upload_performed': False, 'learn': str(learn.relative_to(ROOT)),
        'measurement_source_sha256': sha(Path(__file__)), 'policy_source_sha256': sha(HERE / 'public_policy.py')}
    target = stage / 'measurement.json'
    if checker:
        target = ROOT / 'outputs/handoff/v22/C' / f'v27C-{job}-delivery-v279-r{attempt:02d}.json'
        assert not target.exists()
    raw.atomic_json(target, report)
    print(json.dumps({k: report[k] for k in ('job', 'status', 'delivery_verdict', 'delivery_reasons',
                                           'sha256', 'counters', 'A152', 'max_scored_identity_pct')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    parser.add_argument('--checker', action='store_true')
    parser.add_argument('--attempt', type=int, default=1)
    args = parser.parse_args()
    measure(args.job, args.checker, args.attempt)

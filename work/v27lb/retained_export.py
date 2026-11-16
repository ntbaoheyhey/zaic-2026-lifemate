"""Bridge only c720/c1080 exports to their actual v279 evidence; no launcher."""
import argparse
import ast
import copy
import fcntl
import json
import math
import runpy
import sys
from contextlib import contextmanager

import collect_export as terminal
import prepare_export as producer
import retained1080_operations
import retained_operations
import v26a_public_results
from handoff_monday import checked_review
from measure_public import HERE, ROOT, load, raw, sha
from retained_middle import evidence

PINS = {
    'prepare_export.py': '0e2abb1f3e8787dcb1736dccf378af1362a7fce762ce4888db350e1a550b81f2',
    'check_export.py': '62536268f819fa9bc6b6cab81bc49dc5023039e68936707dda0d8cf8bedb3eeb',
    'collect_export.py': 'cb0c2717b1a65a4699d28333de996592b056976723734d0d21d2a03a5b76e1ac',
}
POINTS = {'c720': retained_operations, 'c1080': retained1080_operations}
BUS = ROOT / 'outputs/handoff/v22'
OLD_SUFFIX = '-delivery-v277.json'
NEW_SUFFIX = '-delivery-v279-r01.json'


def selected(point):
    if point not in POINTS:
        raise ValueError('Only the checked c720/c1080 retained candidates are supported')
    return POINTS[point], f'v27lb-g1d-{point}-merge-01'


def source_pins():
    for name, expected in PINS.items():
        if sha(HERE / name) != expected:
            raise ValueError('Preserve and diagnose changed export helper: ' + name)


def adapted_prepare():
    source_pins()
    tree = ast.parse((HERE / 'prepare_export.py').read_text())
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'prepare']
    if len(functions) != 1:
        raise ValueError('Require exactly the pinned prepare function')
    node = copy.deepcopy(functions[0])
    matches = [item for item in ast.walk(node) if isinstance(item, ast.Constant) and item.value == OLD_SUFFIX]
    if len(matches) != 1:
        raise ValueError('Require exactly one legacy receipt suffix')
    matches[0].value = NEW_SUFFIX
    return ast.Module(body=[node], type_ignores=[])


def require_timing(review):
    counts = review['counters']
    for key, limit in (('timeouts_at_50s', 1), ('samples_over_27_5s_on_t4', 70)):
        value = counts[key]
        if type(value) is not int or not 0 <= value <= limit:
            raise ValueError('Candidate fails the fixed export timing gate: ' + key)
    delta = review['A152']['delta']
    if type(delta) not in (int, float) or not math.isfinite(delta) or delta < -1:
        raise ValueError('Require the finite checked matched A152 gate')


def candidate_evidence(point, view):
    operations, _ = selected(point)
    public_job = operations.JOBS['public']
    path = BUS / 'C' / ('v27C-' + public_job + NEW_SUFFIX)
    review = load(path)  # A missing terminal result must stop before creating any export.
    checked_review(public_job, review, 'pilot_pair_results.py')
    require_timing(review)
    plan, pre, spec, collected = raw.public_evidence(view, public_job, g1=True)
    original_spec, binding = evidence(ROOT, int(point[1:]))
    assert binding == plan['g1_checkpoint'] == review['checkpoint']
    assert {k: v for k, v in spec.items() if k != 'controller'} == {
        k: v for k, v in original_spec.items() if k != 'controller'}
    assert spec == review['spec']
    assert all(plan['pins'][name] == pin for name, pin in review['source_sha256'].items())
    assert pre['plan_sha256'] == review['plan_sha256']
    assert sha(collected / 'collection.json') == review['collection_sha256']
    stage = HERE / 'results' / public_job / 'r01'
    output = stage / 'producer/public.jsonl'
    assert review['file'] == str(output.relative_to(ROOT))
    assert sha(output) == review['sha256'] == sha(stage / 'checker/public.jsonl')
    # Recompute timing from raw traces in each invocation; never rerun the completed A152.
    samples = raw.read_rows([raw.data / 'public_test/public_test.jsonl'])
    catalog = load(raw.data / 'public_test/public_test_tools_catalog.json')
    seen = {app['id'] for app in load(raw.data / 'train/train_tools_catalog.json')['apps']}
    traces = [collected / f'p{i}/public.traces.jsonl' for i in (0, 1)]
    predictions = raw.read_rows([output])
    assert len(predictions) == 634 and set(predictions) == set(samples)
    counts = raw.summarize(predictions, raw.read_rows(traces), samples, catalog, seen,
                           raw.reference_predictions(traces), 't4')[0]
    assert counts == review['counters']
    require_timing({'counters': counts, 'A152': review['A152']})
    return public_job, review


@contextmanager
def export_context(point):
    operations, _ = selected(point)
    source_pins()
    with operations.configured():
        view = operations.scorer.evidence_view()
        with operations.scorer.scoring_context(view):
            public_job, review = candidate_evidence(point, view)
            original = v26a_public_results.public_evidence

            def routed(repo, job, *, g1):
                if repo != ROOT or job != public_job or g1 is not True:
                    raise ValueError('Export requested an unrelated evidence root or public job')
                return original(view, job, g1=True)

            v26a_public_results.public_evidence = routed
            try:
                yield routed, review
            finally:
                v26a_public_results.public_evidence = original


def prepare(point, account):
    operations, job = selected(point)
    if account not in load(BUS / 'LANES.json')['lanes']['B']['accounts']:
        raise ValueError('An owned B account is required')
    with export_context(point) as (routed, _):
        namespace = dict(vars(producer), public_evidence=routed)
        exec(compile(adapted_prepare(), str(HERE / 'prepare_export.py'), 'exec'), namespace)  # noqa: S102 -- pinned function, one literal substitution
        namespace['prepare'](operations.JOBS['public'], job, account)


def check(point):
    _, job = selected(point)
    with export_context(point):
        previous = sys.argv
        try:
            sys.argv = [str(HERE / 'check_export.py'), job]
            runpy.run_path(str(HERE / 'check_export.py'), run_name='__main__')
        finally:
            sys.argv = previous


def collect(point, mode):
    _, job = selected(point)
    source_pins()
    if mode not in {'metadata', 'produce', 'check-metadata'}:
        raise ValueError('Unknown terminal operation')
    work = HERE / 'exports' / job
    with (work / 'collect.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if mode == 'metadata':
            terminal.metadata(job)
            return
        report = terminal.raw_contract(job)
        checker = mode == 'check-metadata'
        target = BUS / 'C' / ('v27C-' + job + '-export-metadata.json') if checker else work / 'metadata-produced.json'
        assert not target.exists(), 'Preserve previous terminal results'
        report.update(time=terminal.now().isoformat(), verdict='GO' if checker else 'PRODUCED_AWAIT_CHECKER',
                      producer_metrics_read=False, separate_checker=checker, weights_downloaded=False,
                      scope='Remote metadata and manifest bindings only; no tensor, image or parity approval.',
                      checker_source_sha256=sha(__file__), reused_source_sha256=PINS['collect_export.py'])
        terminal.atomic_json(target, report)
        print(json.dumps({key: report[key] for key in ('job', 'verdict', 'model_bytes', 'scope')}))


def smoke(point):
    operations, job = selected(point)
    compile(adapted_prepare(), '<retained-export-source-smoke>', 'exec')
    with operations.configured():
        view = operations.scorer.evidence_view()
        with operations.scorer.scoring_context(view):
            plan, pre, _ = operations.scorer.sealed_b(view / 'outputs/kaggle' / operations.JOBS['public'] / 'launch')
            original_spec, binding = evidence(ROOT, int(point[1:]))
            assert binding == plan['g1_checkpoint']
            assert {k: v for k, v in pre['checkpoint_spec'].items() if k != 'controller'} == {
                k: v for k, v in original_spec.items() if k != 'controller'}
    print(json.dumps({'job': job, 'source_and_view_smoke': 'PASS', 'export_prepared': False,
                      'GPU_started': False, 'result_GO': False, 'source_sha256': sha(__file__)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('smoke', 'prepare', 'check', 'metadata', 'produce', 'check-metadata'))
    parser.add_argument('point', choices=POINTS)
    parser.add_argument('--account')
    args = parser.parse_args()
    if args.mode == 'prepare':
        prepare(args.point, args.account)
    elif args.account is not None:
        parser.error('--account applies only to preparation')
    elif args.mode == 'smoke':
        smoke(args.point)
    elif args.mode == 'check':
        check(args.point)
    else:
        collect(args.point, args.mode)

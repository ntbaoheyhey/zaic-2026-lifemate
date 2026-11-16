"""Recompute B public/A152 results with unchanged raw scorers and B-local outputs."""
import argparse
import hashlib
import json
import subprocess
from contextlib import contextmanager
from pathlib import Path

from collect_measurement import (
    BUS,
    HERE,
    JOBS,
    ROOT,
    checked_terminal,
    identity,
    load,
    sha,
)
from measure_public import raw
from public_policy import delivery_reasons
from soup_contract import installed as soup_installed
from transport import installed as transport_installed
from transport import sealed_b
from v26a_kaggle import current_review

VIEW = HERE / 'evidence-view'


def checked_link(link, target):
    target = Path(target).resolve()
    if not target.exists():
        raise ValueError('Evidence target is missing')
    if link.is_symlink():
        if link.resolve() != target:
            raise ValueError('Preserve and diagnose a changed evidence link')
    elif link.exists():
        raise ValueError('Do not overwrite any evidence view path')
    else:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target, target_is_directory=target.is_dir())


def evidence_view():
    VIEW.mkdir(exist_ok=True)
    for relative in ('outputs/handoff', 'outputs/public', 'work/v27', 'research', '.worktrees'):
        checked_link(VIEW / relative, ROOT / relative)
    kaggle = VIEW / 'outputs/kaggle'
    kaggle.mkdir(exist_ok=True)
    for original in (ROOT / 'outputs/kaggle').iterdir():
        if original.name.startswith('v27lb-'):
            continue
        checked_link(kaggle / original.name, original)
    for job in JOBS.values():
        target = kaggle / job
        target.mkdir(exist_ok=True)
        original = ROOT / 'outputs/kaggle' / job
        checked_link(target / 'launch', original / 'launch')
        if (original / 'shared-assets').exists():
            checked_link(target / 'shared-assets', original / 'shared-assets')
        collected = HERE / 'measurements' / job / 'collected'
        if collected.exists():
            checked_link(target / 'collected', collected)
    return VIEW


@contextmanager
def scoring_context(view):
    original_root = raw.root
    raw.root = view
    try:
        with transport_installed(), soup_installed():
            yield
    finally:
        raw.root = original_root


def plan_smoke():
    view = evidence_view()
    rows = []
    with scoring_context(view):
        for job in JOBS.values():
            work, original, pre, claim = identity(job)
            plan, mirrored, _ = sealed_b(view / 'outputs/kaggle' / job / 'launch')
            assert plan == original and mirrored == pre
            current_review(view, plan)
            rows.append({'job': job, 'account': claim['account'], 'sealed_plan_sha256': sha(work / 'preflight.json')})
    report = {'time': raw.now(), 'view_plan_contract': 'PASS', 'GPU_result_GO': False,
        'jobs': rows, 'source_sha256': sha(__file__), 'shared_files_written': False}
    raw.atomic_json(HERE / 'measurement-view-smoke.json', report)
    print(json.dumps(report))


def result(panel, checker, attempt):
    job = JOBS[panel]
    work, _, _, claim = identity(job)
    collection = checked_terminal(work / 'collected', claim)
    assert collection['remote_status'] == 'COMPLETE' and claim['status'] == 'done'
    view = evidence_view()
    base = HERE / 'results' / job / f'r{attempt:02d}'
    stage = base / ('checker' if checker else 'producer')
    assert not stage.exists(), 'Preserve prior measurements; diagnose before a new attempt'
    a152_work, _, _, a152_claim = identity(JOBS['a152'])
    a152_collection = checked_terminal(a152_work / 'collected', a152_claim)
    assert a152_collection['remote_status'] == 'COMPLETE' and a152_claim['status'] == 'done'
    stage.mkdir(parents=True)
    with scoring_context(view):
        a152 = raw.raw_a152(JOBS['a152'], JOBS['public'], stage)
        assert a152['status'] == 'MEASURED' and a152['raw_child_and_parent_reexecuted']
        if panel == 'a152':
            report = {'job': job, 'A152': a152, 'plan_sha256': collection['plan_sha256'],
                      'collection_sha256': sha(work / 'collected/collection.json')}
        else:
            plan, _, spec, col = raw.public_evidence(view, job, g1=True)
            output = stage / 'public.jsonl'
            validation = raw.assemble(raw.data, [col / 'p0', col / 'p1'], output)
            assert validation['samples'] == 634 and validation['kit_validation_exit'] == 0
            produced = base / 'producer/public.jsonl'
            if checker:
                assert output.read_bytes() == produced.read_bytes()
            commit = '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
            source = {name: hashlib.sha256(subprocess.check_output(
                ['git', 'show', commit + ':' + name], cwd=ROOT)).hexdigest() for name in raw.OVERLAYS}
            assert all(plan['pins'][name] == pin for name, pin in source.items())
            assert spec['alpha'] == 1 and spec['controller']['recover_empty_search'] is True
            assert spec['controller']['date_table'] is True and spec['controller']['untranslated_fallback'] is False
            assert spec['controller']['max_recovery_calls'] == 3
            metadata = work / 'collected/remote-metadata-v1.json'
            assert sha(metadata) == collection['remote_metadata_sha256']
            assert 'NvidiaTeslaT4' in metadata.read_text()
            samples = raw.read_rows([raw.data / 'public_test/public_test.jsonl'])
            catalog = load(raw.data / 'public_test/public_test_tools_catalog.json')
            seen = {a['id'] for a in load(raw.data / 'train/train_tools_catalog.json')['apps']}
            traces = [col / f'p{i}/public.traces.jsonl' for i in (0, 1)]
            predictions = raw.read_rows([output])
            counts = raw.summarize(predictions, raw.read_rows(traces), samples, catalog, seen,
                                   raw.reference_predictions(traces), 't4')[0]
            identities = []
            # all_scored uses its real-root file inventory, never the view's symlink paths.
            raw.root = ROOT
            inventory = raw.all_scored()
            raw.root = view
            for item in inventory:
                other = raw.read_rows([ROOT / item['file']])
                assert len(other) == 634 and set(other) == set(predictions)
                same = sum(predictions[key]['state_hash'] == other[key]['state_hash'] for key in other)
                identities.append({**item, 'samples': 634, 'identical_final_states': same,
                                   'identity_pct': same * 100 / 634})
            reasons = delivery_reasons(a152, identities)
            report = {'job': job, 'file': str(produced.relative_to(ROOT)), 'sha256': sha(output),
                'kit_validation': validation, 'A152': a152, 'counters': counts,
                'spec': spec, 'checkpoint': plan['g1_checkpoint'], 'source_commit': commit,
                'source_sha256': source, 'scored_identity_comparisons': identities,
                'max_scored_identity_pct': max(row['identity_pct'] for row in identities),
                'delivery_policy': 'v27.9 section P', 'delivery_reasons': reasons,
                'delivery_verdict': ('NO-GO' if reasons else 'GO') if checker else 'AWAIT_CHECKER',
                'line': 'F5-init G1', 'plan_sha256': collection['plan_sha256'],
                'collection_sha256': sha(work / 'collected/collection.json'),
                'timing_is_delivery_gate': False, 'ship_approval': False, 'public_score': None}
    report.update(time=raw.now(), verdict='GO' if checker else 'PRODUCED_AWAIT_CHECKER',
        producer_metrics_read=False, separate_checker=checker, upload_performed=False,
        measurement_source_sha256=sha(__file__), policy_source_sha256=sha(HERE / 'public_policy.py'))
    name = 'delivery' if panel == 'public' else 'a152'
    target = BUS / 'C' / f'v27C-{job}-{name}-v279-r{attempt:02d}.json' if checker else stage / 'measurement.json'
    assert not target.exists()
    raw.atomic_json(target, report)
    print(json.dumps({key: report[key] for key in ('job', 'verdict', 'A152')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['smoke', 'public', 'a152'])
    parser.add_argument('--checker', action='store_true')
    parser.add_argument('--attempt', type=int, default=1)
    args = parser.parse_args()
    if args.mode == 'smoke':
        plan_smoke()
    else:
        result(args.mode, args.checker, args.attempt)

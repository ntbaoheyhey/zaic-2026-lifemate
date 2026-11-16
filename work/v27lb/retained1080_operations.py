"""Scoped terminal collection and separate raw scoring for the c1080 pair."""
import argparse
import fcntl
import json
from contextlib import contextmanager

import collect_pilot_pair as collector
import pilot_pair_results as scorer
from retained1080_plan_contract import JOBS, installed


@contextmanager
def configured():
    previous = [(module, module.JOBS, module.soup_installed) for module in (collector, scorer)]
    for module, _, _ in previous:
        module.JOBS = JOBS
        module.soup_installed = installed
    try:
        yield
    finally:
        for module, jobs, context in previous:
            module.JOBS, module.soup_installed = jobs, context


def smoke(panel):
    view = scorer.evidence_view()
    job = JOBS[panel]
    with scorer.scoring_context(view):
        work, original, pre, claim = collector.identity(job)
        plan, mirrored, _ = scorer.sealed_b(view / 'outputs/kaggle' / job / 'launch')
        assert plan == original and mirrored == pre
        scorer.current_review(view, plan)
    report = {'time': scorer.raw.now(), 'job': job, 'account': claim['account'],
              'view_plan_contract': 'PASS', 'GPU_result_GO': False,
              'operational_preflight_sha256': scorer.sha(work / 'preflight.json'),
              'adapter_source_sha256': scorer.sha(__file__),
              'collector_source_sha256': scorer.sha(collector.__file__),
              'scorer_source_sha256': scorer.sha(scorer.__file__)}
    target = work / 'view-smoke.json'
    assert not target.exists(), 'Preserve completed live smoke'
    scorer.raw.atomic_json(target, report)
    print(json.dumps({'job': job, 'view_plan_contract': 'PASS', 'GPU_result_GO': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('collect', 'smoke', 'result'))
    parser.add_argument('panel', choices=JOBS)
    parser.add_argument('--checker', action='store_true')
    parser.add_argument('--attempt', type=int, default=1)
    args = parser.parse_args()
    with configured():
        if args.mode == 'smoke':
            smoke(args.panel)
        elif args.mode == 'result':
            scorer.result(args.panel, args.checker, args.attempt)
        else:
            job = JOBS[args.panel]
            with (collector.HERE / 'measurements' / job / 'attempt02/collect.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                print(json.dumps(collector.collect(job)))

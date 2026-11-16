"""Launch the exact completed G1g-final pair through the proven B driver."""
import argparse
from contextlib import contextmanager, nullcontext

import launch_pilot_pair_r02 as driver
from prepare_g1g_final import CHECKER, JOBS, prerequisites
from transport import installed as transport_installed
from transport import sealed_b

BUS, HERE, ROOT, VIEW = driver.BUS, driver.HERE, driver.ROOT, driver.VIEW
load, sha = driver.load, driver.sha
ACCOUNTS = {'public': 'acc20', 'a152': 'acc18'}


def input_slug(job):
    if job not in JOBS.values():
        raise ValueError('Only the checked G1g-final pair is allowed')
    panel = next(key for key, value in JOBS.items() if value == job)
    return f'zaic26-v27lb-g1g-final-{panel}-01-input'


def local_contract(panel):
    blueprint, _, binding = prerequisites()
    job, account = JOBS[panel], ACCOUNTS[panel]
    origin = VIEW / 'outputs/kaggle' / job / 'launch'
    plan, pre, files = sealed_b(origin)
    review_path = BUS / 'C/v27C-v27lb-g1g-final-plans.json'
    review = load(review_path)
    assert review['verdict'] == 'GO' and review['jobs'][panel] == job
    assert review[panel + '_plan_sha256'] == sha(origin / 'plan.local.json')
    assert review[panel + '_preflight_sha256'] == sha(origin / 'cpu-preflight.json')
    assert review['source_sha256'] == sha(HERE / 'prepare_g1g_final.py')
    assert review['checkpoint_checker_sha256'] == sha(CHECKER)
    assert review['transport_sha256'] == sha(HERE / 'transport.py')
    assert plan['g1_checkpoint'] == binding
    assert plan['session'] == 'V27LB' and plan['training'] is False and 'g1_soup' not in plan
    assert plan['finish_by'] == '2026-11-16T16:00:00+07:00'
    assert plan['hard_wall_seconds'] == (11520 if panel == 'public' else 5400)
    assert pre['estimate_hours'] == plan['hard_wall_seconds'] / 3600
    driver.require_window(account, load(BUS / 'LANES.json'), plan['hard_wall_seconds'], plan['finish_by'], driver.now())
    with transport_installed():
        driver.current_review(VIEW, plan)
    original = (ROOT / blueprint['original_path']).parent
    datasets = load(original / 'kernel-metadata.json')['dataset_sources']
    if panel == 'a152':
        datasets = [ref for ref in datasets if not ref.endswith('-input')]
    claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
    kernels = [next(c for c in claims if c['job'] == pre['checkpoint_spec']['job'])['kernel_slug']]
    result = {'job': job, 'account': account, 'session': 'V27LB', 'panel': panel,
              'plan_sha256': pre['plan_sha256'], 'notebook_sha256': pre['notebook_sha256'],
              'preflight_sha256': sha(origin / 'cpu-preflight.json'), 'datasets': datasets, 'kernels': kernels,
              'input_sha256': {name: sha(path) for name, path in files.items()},
              'plan_checker': str(review_path.relative_to(ROOT)), 'plan_checker_sha256': sha(review_path),
              'launcher_sha256': sha(__file__), 'finish_by': plan['finish_by'],
              'estimate_hours': pre['estimate_hours'], 'training': False,
              'physical_gpu_hour_cap': pre['estimate_hours'] * 2,
              'inherited_launcher_sha256': sha(HERE / 'launch_pilot_pair_r02.py'),
              'storage_suffix': 'attempt02/r02 inherited storage labels; first G1g-final push'}
    return plan, pre, files, original, result


@contextmanager
def configured():
    replacements = {'JOBS': JOBS, 'ACCOUNTS': ACCOUNTS, 'input_slug': input_slug,
                    'local_contract': local_contract, 'soup_installed': nullcontext}
    original = {name: getattr(driver, name) for name in replacements}
    for name, value in replacements.items():
        setattr(driver, name, value)
    try:
        yield
    finally:
        for name, value in original.items():
            setattr(driver, name, value)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', choices=JOBS)
    parser.add_argument('mode', choices=('plan', 'check', 'access', 'prepare', 'push'))
    args = parser.parse_args()
    with configured():
        driver.main(args.panel, args.mode)

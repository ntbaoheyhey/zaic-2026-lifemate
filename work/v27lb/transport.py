"""Read genuine V27LB seals without changing historical helpers on disk."""
import hashlib
import json
import re
import zlib
from contextlib import contextmanager
from pathlib import Path

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sealed_b(launch):
    launch = Path(launch)
    plan, pre = load(launch / 'plan.local.json'), load(launch / 'cpu-preflight.json')
    prefix = 'public' if pre['panel'] == 'public' else 'v22'
    if (not re.fullmatch(r'v27lb-[a-z0-9-]+', plan['job'])
            or launch.parent.name != plan['job']
            or plan.get('session') != 'V27LB'
            or plan.get('v27lb_authorization') != 'USER-APPROVED v27.9-B4'
            or pre['panel'] not in {'public', 'A152'} or pre.get('passed') is not True
            or plan.get('training') is not False or not 0 < plan['hard_wall_seconds'] <= 11520
            or sha(launch / 'plan.local.json') != pre['plan_sha256']
            or sha(launch / 'kernel/notebook.ipynb') != pre['notebook_sha256']
            or sha(launch / f'input/{prefix}-worker.py') != pre['worker_sha256']
            or zlib.decompress((launch / f'input/{prefix}-plan.zlib').read_bytes())
            != (launch / 'plan.local.json').read_bytes()
            or any('scoring' in name or name.startswith('pools/') for name in plan['pins'])):
        raise ValueError('Require the exact sealed inference-only V27LB job')
    files = {name: launch / 'input' / name for name in (f'{prefix}-plan.zlib', f'{prefix}-worker.py')}
    for asset in plan.get('external_assets', []):
        file = launch.parent / 'shared-assets' / asset['name']
        if Path(asset['name']).name != asset['name'] or sha(file) != asset['sha256']:
            raise ValueError('Pinned shared B input changed')
        files[asset['name']] = file
    return plan, pre, files


@contextmanager
def installed():
    import v26a_kaggle
    import v26a_public_results
    import v27a_final_a152

    originals = [(module, module.sealed) for module in (v26a_kaggle, v26a_public_results, v27a_final_a152)]
    original_sealed = v26a_kaggle.sealed
    original_seal = v27a_final_a152.seal
    original_checked = v27a_final_a152.checked_public

    def scoped(launch):
        if Path(launch).parent.name.startswith('v27lb-'):
            return sealed_b(launch)
        return original_sealed(launch)

    def seal_a152(plan, worker, output):
        if plan['job'].startswith('v27lb-'):
            plan.update(session='V27LB', v27lb_authorization='USER-APPROVED v27.9-B4',
                        finish_by='2026-11-16T16:00:00+07:00')
        return original_seal(plan, worker, output)

    def checked_a152(repo, plan):
        if not plan['job'].startswith('v27lb-soup-g1d-first-c1440-'):
            return original_checked(repo, plan)
        from soup_contract import checked_soup

        repo = Path(repo)
        public, pre, _ = sealed_b(repo / 'outputs/kaggle' / plan['g1_matched_public']['job'] / 'launch')
        v26a_kaggle.current_review(repo, public)
        checked_soup(repo, public)
        training, _, _ = original_sealed(repo / 'outputs/kaggle' / public['g1_checkpoint']['job'] / 'launch')
        assert plan['g1_matched_parent_job'] == v27a_final_a152.parent_reference(training['init_spec']['job'])
        return v27a_final_a152.matched_spec(plan, public, pre['plan_sha256'],
            repo / 'outputs/kaggle' / plan['job'] / 'shared-assets')

    for module, _ in originals:
        module.sealed = scoped
    v27a_final_a152.seal = seal_a152
    v27a_final_a152.checked_public = checked_a152
    try:
        yield
    finally:
        for module, original in originals:
            module.sealed = original
        v27a_final_a152.seal = original_seal
        v27a_final_a152.checked_public = original_checked

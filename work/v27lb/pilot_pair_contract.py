"""Exact host contract for the authorized G1d-c360/G1g-c284 uniform soup."""
import base64
import json
from contextlib import contextmanager
from pathlib import Path

PREFIX = 'v27lb-soup-g1d-first-g1g-first-'
PARENTS = ('v26a-g1d-first-public-01', 'v26a-g1g-first-public-01')


def matched_spec(plan, public, public_sha256, assets=None):
    """Match the genuine checked pilot-pair stack without altering its mode."""
    import hashlib

    from v22_assets import expand_assets

    if assets is not None:
        plan = expand_assets(plan, assets)
    binding = public.get('g1_checkpoint', {})
    match = plan.get('g1_matched_public', {})
    soup = public.get('g1_soup', {})
    if (public.get('job') != PREFIX + 'public-01' or plan.get('job') != PREFIX + 'a152-01'
            or binding.get('job') != 'v26a-g1d-pilot-03' or binding.get('arm') != 'G1d'
            or binding.get('mode') != 'pilot' or binding.get('sources_seen') != 360
            or binding.get('prefix') != 'fit/checkpoints/c00000360'
            or binding.get('pilot_gate', {}).get('verdict') != 'PASS'
            or tuple(row.get('job') for row in soup.get('parents', [])) != PARENTS
            or plan.get('g1_soup') != soup
            or match.get('job') != public['job'] or match.get('plan_sha256') != public_sha256
            or public.get('training') is not False or public.get('mode') != 'public-audio'
            or any(plan.get(k) != public.get(k) for k in (
                'g1_checkpoint', 'g1_review', 'controller_freeze_sha256', 'v26_flags', 'model', 'packages'))
            or not plan.get('controller_freeze_sha256')
            or plan.get('v26_flags') != {
                'recover_empty_search': True, 'date_table': True, 'untranslated_fallback': False}):
        raise ValueError('Require the exact checked pilot-pair public/A152 stack')
    extras = set(plan['files']) - set(public['files'])
    if any(n != 'scripts/v26a_a152_worker.py' and not n.startswith('g1-evaluation/') for n in extras):
        raise ValueError('Matched pilot A152 contains an unreviewed source addition')
    for name, encoded in public['files'].items():
        raw = base64.b64decode(plan['files'].get(name, ''), validate=True)
        if (plan['files'].get(name) != encoded or name not in plan['pins']
                or hashlib.sha256(raw).hexdigest() != plan['pins'][name]
                or plan['pins'][name] != public['pins'][name]):
            raise ValueError('Matched pilot A152 source, model or reference bytes changed')
    return json.loads(base64.b64decode(public['files']['spec.json'], validate=True))


def require_pair(checkpoints, initializers, seeds):
    if len(checkpoints) != 2 or len(initializers) != 2 or initializers[0] != initializers[1]:
        raise ValueError('Require exactly two checkpoints with identical initialization')
    expected = [('v26a-g1d-pilot-03', 360), ('v26a-g1g-pilot-01', 284)]
    for checkpoint, (job, count) in zip(checkpoints, expected, strict=True):
        gate = checkpoint.get('pilot_gate', {})
        if (checkpoint.get('job') != job or checkpoint.get('arm') != 'G1d'
                or checkpoint.get('mode') != 'pilot' or checkpoint.get('sources_seen') != count
                or checkpoint.get('prefix') != f'fit/checkpoints/c{count:08d}'
                or gate.get('verdict') != 'PASS' or gate.get('job') != job
                or gate.get('sources_seen') != count):
            raise ValueError('Only the exact checked G1d c360/G1g c284 pilot pair is authorized')
    if len(seeds) != 2 or seeds[1] != 2:
        raise ValueError('G1g must retain its seed2 recipe')


def checked_soup(repo, plan):
    from v22_assets import expand_assets
    from v26a_kaggle import current_review, sealed
    from v26a_public import checkpoint_evidence
    from v26a_score import checked_collection
    from v26a_training_plan import load, sha
    from v27a_soup import combine

    repo = Path(repo)
    assert plan['job'].startswith(PREFIX)
    records = plan['g1_soup']
    assert set(records) == {'parents'}
    assert tuple(row['job'] for row in records['parents']) == PARENTS
    parents, specs, bindings, inits, seeds = [], [], [], [], []
    for row in records['parents']:
        launch = repo / 'outputs/kaggle' / row['job'] / 'launch'
        parent, pre, _ = sealed(launch)
        assert pre['panel'] == 'public' and 'g1_soup' not in parent
        assert sha(launch / 'plan.local.json') == row['plan_sha256']
        current_review(repo, parent)
        binding = parent['g1_checkpoint']
        review = load(repo / row['checker'])
        assert sha(repo / row['checker']) == row['checker_sha256']
        assert review['verdict'] == 'GO' and review['binding'] == binding
        directory = repo / 'outputs/kaggle' / binding['job']
        training, _, _ = sealed(directory / 'launch')
        collection = checked_collection(directory / 'collected', binding['job'])
        spec, derived = checkpoint_evidence(training, directory / 'collected', collection,
                                           verified_gate=binding['pilot_gate'])
        assert all(binding[key] == value for key, value in derived.items())
        measured = pre['checkpoint_spec']
        assert {k: v for k, v in measured.items() if k != 'controller'} == {
            k: v for k, v in spec.items() if k != 'controller'}
        parents.append(parent)
        specs.append(measured)
        bindings.append(binding)
        inits.append(training['init_spec'])
        seeds.append(training['config']['arm']['seed'])
    require_pair(bindings, inits, seeds)
    expanded = expand_assets(plan, repo / 'outputs/kaggle' / plan['job'] / 'shared-assets')
    actual = json.loads(base64.b64decode(expanded['files']['spec.json'], validate=True))
    assert actual == combine(*specs) and plan['g1_checkpoint'] == bindings[0]
    for key in ('model', 'packages', 'g1_review', 'controller_freeze_sha256', 'v26_flags'):
        assert plan[key] == parents[0][key]
    for name, encoded in parents[0]['files'].items():
        if name not in {'spec.json', 'reference.json'}:
            assert expanded['files'].get(name) == encoded
    return parents[1], specs[1]


@contextmanager
def installed():
    import v26a_score
    import v27a_final_a152
    import v27a_soup

    original_soup = v27a_soup.checked_soup
    original_standalone = v26a_score.standalone_checkpoint
    original_matched = v27a_final_a152.matched_spec

    def matched(plan, public, public_sha256, assets=None):
        if public['job'].startswith(PREFIX):
            return matched_spec(plan, public, public_sha256, assets)
        return original_matched(plan, public, public_sha256, assets)

    def soup(repo, plan):
        return checked_soup(repo, plan) if plan['job'].startswith(PREFIX) else original_soup(repo, plan)

    def standalone(repo, plan):
        if not plan['job'].startswith(PREFIX):
            return original_standalone(repo, plan)
        from v26a_kaggle import current_review, sealed
        from v27a_final_a152 import checked_public

        current_review(repo, plan)
        checked_soup(repo, plan)
        training, pre, _ = sealed(Path(repo) / 'outputs/kaggle' / plan['g1_checkpoint']['job'] / 'launch')
        return training, pre, checked_public(repo, plan)

    v27a_soup.checked_soup = soup
    v26a_score.standalone_checkpoint = standalone
    v27a_final_a152.matched_spec = matched
    try:
        yield
    finally:
        v27a_soup.checked_soup = original_soup
        v26a_score.standalone_checkpoint = original_standalone
        v27a_final_a152.matched_spec = original_matched

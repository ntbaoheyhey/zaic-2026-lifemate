"""Narrow host-side support for the user-approved G1d first/c1440 soup."""
import base64
import json
from contextlib import contextmanager
from pathlib import Path


def require_first_middle(checkpoints, initializers):
    if len(checkpoints) != 2 or len(initializers) != 2 or initializers[0] != initializers[1]:
        raise ValueError('Require the identical initializer for two checkpoints')
    first = next((c for c in checkpoints if c.get('mode') == 'pilot'), {})
    middle = next((c for c in checkpoints if c.get('mode') == 'retained'), {})
    gate = first.get('pilot_gate', {})
    if not (first.get('job') == 'v26a-g1d-pilot-03'
            and first.get('arm') == middle.get('arm') == 'G1d'
            and first.get('sources_seen') == 360
            and first.get('prefix') == 'fit/checkpoints/c00000360'
            and gate.get('verdict') == 'PASS' and gate.get('sources_seen') == 360
            and gate.get('job') == first.get('job')
            and middle.get('job') == 'v26a-g1d-final-01'
            and middle.get('sources_seen') == 1440
            and middle.get('prefix') == 'fit/checkpoints/c00001440'
            and middle.get('retained_from_complete_sources') == 2600):
        raise ValueError('Only the approved G1d c360/c1440 pair is supported here')


def checked_soup(repo, plan):
    from v22_assets import expand_assets
    from v26a_kaggle import current_review, sealed
    from v26a_public import checkpoint_evidence
    from v26a_score import checked_collection
    from v26a_training_plan import load, sha
    from v27a_retained import retained_evidence
    from v27a_soup import combine

    repo = Path(repo)
    assert plan['job'].startswith('v27lb-soup-g1d-first-c1440-')
    records = plan['g1_soup']
    assert set(records) == {'parents'} and len(records['parents']) == 2
    parents, specs, initializers, checkpoints = [], [], [], []
    for record in records['parents']:
        launch = repo / 'outputs/kaggle' / record['job'] / 'launch'
        parent, pre, _ = sealed(launch)
        assert 'g1_soup' not in parent and pre['panel'] == 'public'
        assert sha(launch / 'plan.local.json') == record['plan_sha256']
        current_review(repo, parent)
        checkpoint = parent['g1_checkpoint']
        review_path = repo / record['checker']
        review = load(review_path)
        assert sha(review_path) == record['checker_sha256'] and review['verdict'] == 'GO'
        assert review['binding'] == checkpoint
        training_path = repo / 'outputs/kaggle' / checkpoint['job']
        training, _, _ = sealed(training_path / 'launch')
        collection = checked_collection(training_path / 'collected', checkpoint['job'])
        if checkpoint['mode'] == 'retained':
            raw_spec, binding = retained_evidence(repo, checkpoint['job'])
        else:
            raw_spec, binding = checkpoint_evidence(training, training_path / 'collected', collection,
                                                    verified_gate=checkpoint['pilot_gate'])
        assert all(checkpoint[k] == value for k, value in binding.items())
        spec = json.loads(base64.b64decode(parent['files']['spec.json'], validate=True))
        assert {k: v for k, v in spec.items() if k != 'controller'} == {
            k: v for k, v in raw_spec.items() if k != 'controller'}
        parents.append(parent)
        specs.append(spec)
        checkpoints.append(checkpoint)
        initializers.append(training['init_spec'])
    require_first_middle(checkpoints, initializers)
    expanded = expand_assets(plan, repo / 'outputs/kaggle' / plan['job'] / 'shared-assets')
    actual = json.loads(base64.b64decode(expanded['files']['spec.json'], validate=True))
    assert actual == combine(*specs)
    assert plan['g1_checkpoint'] == parents[0]['g1_checkpoint']
    for key in ('model', 'packages', 'g1_review', 'controller_freeze_sha256', 'v26_flags'):
        assert plan[key] == parents[0][key]
    for name, encoded in parents[0]['files'].items():
        if name not in {'spec.json', 'reference.json'}:
            assert expanded['files'].get(name) == encoded
    return parents[1], specs[1]


@contextmanager
def installed():
    import v27a_soup

    original = v27a_soup.checked_soup

    def scoped(repo, plan):
        if plan['job'].startswith('v27lb-'):
            return checked_soup(repo, plan)
        return original(repo, plan)

    v27a_soup.checked_soup = scoped
    try:
        yield
    finally:
        v27a_soup.checked_soup = original

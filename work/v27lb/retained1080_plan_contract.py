"""Scoped host support for one genuine B4 retained public/A152 pair."""
from contextlib import contextmanager
from pathlib import Path

from retained_middle import evidence
from transport import sealed_b

PREFIX = 'v27lb-g1d-c1080-'
JOBS = {panel: PREFIX + panel + '-01' for panel in ('public', 'a152')}


def require_public(plan):
    binding = plan.get('g1_checkpoint', {})
    if (plan.get('job') != JOBS['public'] or plan.get('training') is not False
            or plan.get('session') != 'V27LB' or 'g1_soup' in plan
            or binding.get('job') != 'v26a-g1d-final-01' or binding.get('arm') != 'G1d'
            or binding.get('mode') != 'retained' or binding.get('sources_seen') != 1080
            or binding.get('prefix') != 'fit/checkpoints/c00001080'
            or binding.get('retained_from_complete_sources') != 2600):
        raise ValueError('Only the genuine c1080 B4 public binding is authorized')


def checked_public(repo, plan, original_matched):
    import v27a_final_a152
    from v26a_kaggle import current_review, sealed

    if plan.get('job') != JOBS['a152']:
        raise ValueError('Unknown B4 retained A152 job')
    repo = Path(repo)
    public, pre, _ = sealed_b(repo / 'outputs/kaggle' / JOBS['public'] / 'launch')
    require_public(public)
    current_review(repo, public)
    spec, binding = evidence(repo, 1080)
    assert binding == public['g1_checkpoint']
    assert {k: v for k, v in spec.items() if k != 'controller'} == {
        k: v for k, v in pre['checkpoint_spec'].items() if k != 'controller'}
    training, _, _ = sealed(repo / 'outputs/kaggle' / binding['job'] / 'launch')
    assert plan['g1_matched_parent_job'] == v27a_final_a152.parent_reference(training['init_spec']['job'])
    return original_matched(plan, public, pre['plan_sha256'],
                            repo / 'outputs/kaggle' / plan['job'] / 'shared-assets')


@contextmanager
def installed():
    import v26a_score
    import v27a_final_a152

    original_matched = v27a_final_a152.matched_spec
    original_checked = v27a_final_a152.checked_public
    original_standalone = v26a_score.standalone_checkpoint

    def matched(plan, public, public_sha256, assets=None):
        if public.get('job') not in JOBS.values():
            return original_matched(plan, public, public_sha256, assets)
        require_public(public)
        if plan.get('job') != JOBS['a152']:
            raise ValueError('Retained matched job changed')
        old_contract = v27a_final_a152.retained_contract
        v27a_final_a152.retained_contract = lambda binding: binding == public['g1_checkpoint']
        try:
            return original_matched(plan, public, public_sha256, assets)
        finally:
            v27a_final_a152.retained_contract = old_contract

    def checked(repo, plan):
        if plan.get('job') == JOBS['a152']:
            return checked_public(repo, plan, matched)
        return original_checked(repo, plan)

    def standalone(repo, plan):
        if plan.get('job') != JOBS['a152']:
            return original_standalone(repo, plan)
        from v26a_kaggle import current_review, sealed

        current_review(repo, plan)
        spec = checked(repo, plan)
        training, pre, _ = sealed(Path(repo) / 'outputs/kaggle' / plan['g1_checkpoint']['job'] / 'launch')
        return training, pre, spec

    v27a_final_a152.matched_spec = matched
    v27a_final_a152.checked_public = checked
    v26a_score.standalone_checkpoint = standalone
    try:
        yield
    finally:
        v27a_final_a152.matched_spec = original_matched
        v27a_final_a152.checked_public = original_checked
        v26a_score.standalone_checkpoint = original_standalone

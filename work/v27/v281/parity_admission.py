"""Parity admission keeps calendar hours separate from physical T4-pair quota."""
import math
from datetime import datetime, timedelta
from common import ROOT
import kaggle_claims

WALL_SECONDS = 9000
PHYSICAL_HOURS = 5
FINISH = '2026-11-16T20:00:00+07:00'
LATEST_START = '2026-11-16T17:30:00+07:00'
EXCLUDED = {'acc13', 'acc14', 'acc15', 'acc21'}


def caps(mode, shard):
    if (mode, shard) not in {('p50', 0), ('p50', 1), ('p30', 0), ('p30', 1), ('notebook', 0)}:
        raise ValueError('Only the five registered mode/shard pairs')
    return (7200, 4) if shard == 1 else (9000, 5)


def budget(stamp, plan):
    if stamp.tzinfo is None:
        raise ValueError('Timezone required')
    wall, physical = caps(plan['mode'], plan['shard'])
    if (plan['hard_wall_seconds'] != wall
            or plan['physical_gpu_hour_cap'] != physical
            or stamp > datetime.fromisoformat(LATEST_START)
            or stamp + timedelta(seconds=wall) > datetime.fromisoformat(FINISH)):
        raise ValueError('Fixed parity cap must fit the actual deadline')
    return wall / 3600


def live_admission(api, metadata, document, session, account, plan, *, new_kernel,
                   concurrency_path=ROOT / 'outputs/handoff/kaggle-concurrency.json'):
    if session != 'V27' or account in EXCLUDED:
        raise ValueError('Account excluded or wrong session')
    hours = budget(datetime.now().astimezone(), plan)
    physical = plan['physical_gpu_hour_cap']
    active = [c for c in document['claims']
              if c.get('account') == account and c.get('status') in kaggle_claims.BUSY]
    for claim in active:
        prior_wall, prior_physical = caps(claim.get('mode'), claim.get('shard'))
        if (claim.get('session') != 'V27'
                or not claim.get('v281_parity')
                or claim.get('gpu_hours_estimate') != prior_wall / 3600
                or claim.get('hard_wall_seconds') != prior_wall
                or claim.get('physical_gpu_hour_cap') != prior_physical):
            raise ValueError('Only explicit W4b parity claims may share an account')
    evidence = kaggle_claims.live_admission(
        api, metadata, document, session, account, hours, next_deadline=FINISH,
        new_kernel=new_kernel, concurrency_path=concurrency_path)
    if set(evidence['inventory_gpu_jobs']) != {c['job'] for c in active}:
        raise ValueError('Live inventory and existing claims differ')
    # Full existing caps are conservative even when an earlier job has run awhile.
    required = sum(c['physical_gpu_hour_cap'] for c in active) + physical + 1.0
    quota = evidence['gpu_hours_remaining']
    if not math.isfinite(quota) or quota < required:
        raise ValueError('Quota must cover all physical caps plus one-hour reserve')
    return {**evidence, 'physical_gpu_hours_required_with_reserve': required,
            'existing_full_physical_caps_reserved': required - physical - 1,
            'physical_gpu_hour_cap': physical, 'wall_cap_hours': hours,
            'calendar_quota_units_separate': True}

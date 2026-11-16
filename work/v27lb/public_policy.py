"""The explicit v27.9 public handoff gates; timing belongs to model selection."""
import math


def delivery_reasons(a152, identities):
    reasons = []
    if a152.get('status') == 'MEASURED':
        delta = a152.get('delta')
        if type(delta) not in (int, float) or not math.isfinite(delta) or delta < -1:
            reasons.append('Matched A152 delta is below -1 or invalid')
    elif not (a152.get('status') == 'PILOT_PASS' and a152.get('pilot_gate') == 'PASS'
              and a152.get('raw_child_and_parent_reexecuted') is True):
        reasons.append('Require matched A152 >= -1 or a raw-bound earlier checkpoint PASS')
    if not identities:
        reasons.append('Scored-file identity inventory is unavailable')
    for row in identities:
        total, identical = row.get('samples'), row.get('identical_final_states')
        if total != 634 or type(identical) is not int or not 0 <= identical <= total:
            reasons.append('Invalid scored-file identity comparison')
        elif identical * 100 >= 98 * total:
            reasons.append('Final-state identity is >=98% to a scored file')
    return reasons

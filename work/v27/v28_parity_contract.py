"""Host-only v28 P50 allowance; never included in frozen inference source."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
def load(path):
    return json.loads(Path(path).read_text())
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def p50_v28(reference, actual, traces, expected=634):
    from v24_release_parity import aligned, p50_comparison
    aligned(reference, actual, expected)
    aligned(actual, traces, expected)
    report = p50_comparison(reference, actual, expected=expected)
    evidence = []
    for diff in report['differences']:
        i = diff['index']
        ref, row, trace = reference[i], actual[i], traces[i]
        calls = row['tool_calls']
        prefix = len(calls) < len(ref['tool_calls']) and calls == ref['tool_calls'][:len(calls)]
        hard = (trace.get('stop_reason') == 'hard_timeout' and trace.get('watchdog_fired') is True
                and trace.get('watchdog_seconds') == 50 and trace.get('model_work_seconds') == 48.5
                and trace.get('execution_error') is False and trace.get('state_hash_known') is True
                and trace.get('actual_calls_complete') is True)
        elapsed = trace.get('elapsed_seconds')
        measured = isinstance(elapsed, (int,float)) and 48.5 <= elapsed <= 50 and int(elapsed*1000) == row['time']
        evidence.append({**diff, 'strict_call_prefix': prefix, 'hard_timeout_confirmed': hard,
                         'measured_timeout_confirmed': measured, 'permitted': prefix and hard and measured})
    report.update(differences=evidence,
                  permitted_hard_timeout_prefixes=sum(r['permitted'] for r in evidence),
                  v28_identity_pass=len(evidence) <= 3 and all(r['permitted'] for r in evidence),
                  acceptance='v28 W1.2: at most3 strict call prefixes caused by verified50s hard timeout; actual identity count retained.')
    return report

def valid_p50(report):
    p = report.get('p50', {})
    ds = p.get('differences', [])
    return (p.get('samples') == 634 and type(p.get('identical')) is int
            and p['identical'] + len(ds) == 634 and 0 <= len(ds) <= 3
            and p.get('v28_identity_pass') is True
            and p.get('permitted_hard_timeout_prefixes') == len(ds)
            and p.get('all_identical') == (len(ds) == 0)
            and all(d.get('permitted') is True and d.get('strict_call_prefix') is True
                    and d.get('hard_timeout_confirmed') is True and d.get('measured_timeout_confirmed') is True for d in ds))

def timing_authority(timeouts, slow):
    path = ROOT/'work/v27/c720-timing-decision-v28.json'
    decision = load(path)
    assert decision['decision'] == 'CONTINUE_C720'
    assert decision['user_answer'] == 'Tiếp tục c720 (khuyến nghị)'
    assert decision['timing_exception_user_approved'] and not decision['source_change_approved']
    assert (timeouts,slow) == (decision['timeouts_at_50s'], decision['T4_over_27_5s'])
    for rel,pin in decision['evidence'].items():
        assert sha(ROOT/rel) == pin
    p30 = load(ROOT/'outputs/handoff/v22/C/v27C-w2-c720-supplement-v28.json')
    assert p30['verdict'] == 'GO' and p30['separate_checker']
    assert p30['hard_kills'] == p30['worker_restarts'] == 0
    return {'numeric_gate_pass':timeouts <= 1 and slow <= 70,
            'user_approved':True,'decision_sha256':sha(path)}

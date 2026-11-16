"""Collect pinned pilot measurements and apply the already registered gates."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from lifemate.run_io import atomic_json
from v22_results import append_results, collected_rows
from v23_pilot import verdict

bus = Path('outputs/handoff/v22')
manifest = json.loads((bus / 'v234-pilot-inputs.json').read_text())
measurements = {}
plans = {}
evidence = {}
added = 0
existing_results = [json.loads(line) for line in (bus / 'RESULTS.jsonl').read_text().splitlines()]
for variant, record in manifest['arms'].items():
    job = record['job']
    collected = Path('outputs/kaggle') / job / 'collected'
    receipt_path = collected / 'collection.json'
    if not receipt_path.exists():
        continue
    plan_path = Path('kaggle/jobs') / job / 'plan.local.json'
    assert hashlib.sha256(plan_path.read_bytes()).hexdigest() == record['control_sha256']
    plan = json.loads(plan_path.read_text())
    receipt = json.loads(receipt_path.read_text())
    rows = collected_rows(plan, collected)
    added += append_results(bus / 'RESULTS.jsonl', rows)
    latest_path = collected / 'fit/latest.json'
    if not latest_path.exists():
        continue
    assert receipt['files_sha256']['fit/latest.json'] == hashlib.sha256(latest_path.read_bytes()).hexdigest()
    latest = json.loads(latest_path.read_text())
    expected_sources = plan.get('resume', {}).get('next_position', {}).get('sources_seen', 0) + plan['pilot']['max_sources']
    if latest['sources_seen'] != expected_sources:
        continue
    panels = {}
    for path in (collected / 'fit/evaluation' / latest['checkpoint']).glob('*.summary.json'):
        relative = path.relative_to(collected).as_posix()
        assert receipt['files_sha256'][relative] == hashlib.sha256(path.read_bytes()).hexdigest()
        item = json.loads(path.read_text())
        item['watchdog_seconds'] = item['watchdog']
        panels[item['panel']] = item
    measurements[variant] = panels
    plans[variant] = plan
    evidence[variant] = {'collection': str(receipt_path), 'checkpoint': latest['checkpoint'], 'sources_seen': expected_sources}

decisions = {}
for variant, record in manifest['arms'].items():
    if variant in {'P-CTL', 'P-FRESH-CTL'}:
        continue
    measured = measurements.get(variant, {})
    arm = variant.removeprefix('P-')
    control_name = 'P-CTL' if arm in {'F4w', 'F4syn'} else 'P-FRESH-CTL'
    control = measurements.get(control_name)
    if arm in {'F4w', 'F4syn'}:
        if measured and control:
            assert plans[variant]['config']['evaluation_spec']['asr_sha256'] == plans[control_name]['config']['evaluation_spec']['asr_sha256']
        decision = verdict(arm, measured, control)
    else:
        reference = (control or {}).get('H20')
        if reference and reference.get('complete') is not True:
            reference = None
        decision = verdict(arm, measured, reference_h20=reference)
    decisions[variant] = {**decision, 'job': record['job'], 'control': control_name, 'evidence': evidence.get(variant)}
    if decision['status'] != 'COMPLETE':
        continue
    audio = measured['A152']
    record_row = {
        'session': 'A', 'time': datetime.now().astimezone().isoformat(),
        'checkpoint': f"{plans[variant]['config']['arm_name']}-c{audio['sources_seen']}",
        'arm': arm, 'sources_seen': audio['sources_seen'],
        'metric': 'pilot_verdict', 'value': decision['value'],
        'checks': decision['checks'], 'timeouts': audio['timeouts'],
        'empty': audio['empty'], 'asr': audio['asr'], 'watchdog': 50,
        'job': record['job'], 'control_job': manifest['arms'][control_name]['job'],
        'measurements': {k: {f: v.get(f) for f in ['value', 'empty', 'timeouts', 'sources_seen']} for k, v in measured.items()},
        'control_measurements': {k: {f: v.get(f) for f in ['value', 'empty', 'timeouts', 'sources_seen']} for k, v in (control or {}).items()},
        'evidence': evidence[variant],
    }
    previous = next((r for r in existing_results if r.get('job') == record['job'] and r.get('metric') == 'pilot_verdict'), None)
    if previous and previous.get('checks') != record_row['checks']:
        # Preserve the measured first verdict; the user's later rule change is a separate event.
        amendment = json.loads((bus / 'v23A-F4syn-gate-amendment.json').read_text())
        assert record['job'] == 'v234a-p-f4syn-01' and arm == 'F4syn'
        assert amendment['status'] == 'USER_APPROVED' and amendment['synth_hold_minimum'] == 91.8
        assert any(r.get('job') == record['job'] and r.get('metric') == 'pilot_rule_amendment' for r in existing_results)
        expected = {k: v for k, v in previous.items() if k != 'time'}
        expected['checks'] = {**expected['checks'], 'synth_hold': True}
        assert expected == {k: v for k, v in record_row.items() if k != 'time'}
        decisions[variant]['rule_amendment'] = 'v23A-F4syn-gate-amendment.json'
    else:
        added += append_results(bus / 'RESULTS.jsonl', [record_row])
atomic_json(bus / 'v234-pilot-verdicts.json', {
    'time': datetime.now().astimezone().isoformat(),
    'authority': 'codex-v23-A section8', 'decisions': decisions,
    'controls': {k: evidence[k] for k in ['P-CTL', 'P-FRESH-CTL'] if k in evidence},
})
print(json.dumps({'measurements_added': added, 'verdicts': {k: v['value'] for k, v in decisions.items()}}))

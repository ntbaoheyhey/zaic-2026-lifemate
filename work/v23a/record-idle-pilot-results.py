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
manifest = json.loads((bus / 'v23A-idle-pilot-inputs.json').read_text())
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
    plan_path = Path('outputs/kaggle') / job / 'launch/plan.local.json'
    if not plan_path.exists():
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

old_manifest=json.loads((bus/'v234-pilot-inputs.json').read_text())
ref_record=old_manifest['arms']['P-FRESH-CTL']
ref_collected=Path('outputs/kaggle')/ref_record['job']/'collected'
ref_path=ref_collected/'fit/evaluation/c00000120/H20.summary.json'
ref_receipt=json.loads((ref_collected/'collection.json').read_text())
assert ref_receipt['files_sha256'][ref_path.relative_to(ref_collected).as_posix()]==hashlib.sha256(ref_path.read_bytes()).hexdigest()
reference=json.loads(ref_path.read_text());reference['watchdog_seconds']=reference['watchdog']
measurements['P-FRESH-CTL']={'H20':reference}
decisions = {}
for variant, record in manifest['arms'].items():
    if variant == 'P-F5-CTL':
        continue
    measured = measurements.get(variant, {})
    arm = variant.removeprefix('P-')
    control_name = 'P-F5-CTL' if arm == 'F5syn' else 'P-FRESH-CTL'
    control = measurements.get(control_name)
    if arm == 'F5syn':
        if measured and control:
            assert plans[variant]['config']['evaluation_spec']['asr_sha256'] == plans[control_name]['config']['evaluation_spec']['asr_sha256']
        decision = verdict('F4syn', measured, control)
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
        'job': record['job'], 'control_job': (manifest['arms'].get(control_name) or ref_record)['job'],
        'measurements': {k: {f: v.get(f) for f in ['value', 'empty', 'timeouts', 'sources_seen']} for k, v in measured.items()},
        'control_measurements': {k: {f: v.get(f) for f in ['value', 'empty', 'timeouts', 'sources_seen']} for k, v in (control or {}).items()},
        'evidence': evidence[variant],
    }
    added += append_results(bus / 'RESULTS.jsonl', [record_row])
atomic_json(bus / 'v23A-idle-pilot-verdicts.json', {
    'time': datetime.now().astimezone().isoformat(),
    'authority': 'codex-v23-A section8', 'decisions': decisions,
    'controls': {k: evidence[k] for k in ['P-F5-CTL'] if k in evidence},
})
print(json.dumps({'measurements_added': added, 'verdicts': {k: v['value'] for k, v in decisions.items()}}))

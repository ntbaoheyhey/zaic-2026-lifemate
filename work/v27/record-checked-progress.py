"""Record completed checker results without changing selection or public budget."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
bus = root / 'outputs/handoff/v22'
stamp = datetime.now().astimezone().isoformat()
claims = load(root / 'outputs/handoff/kaggle-claims.json')['claims']
records, arms = [], {}
for letter in 'abcdefg':
    cpath = bus / f'C/v27C-g1{letter}-final-checkpoint.json'
    if not cpath.exists():
        continue
    check = load(cpath)
    assert check['verdict'] == 'GO'
    collection = root / 'outputs/kaggle' / check['job'] / 'collected/collection.json'
    assert sha(collection) == check['collection_sha256']
    row = {'time': stamp, 'session': 'V27', 'job': check['job'],
           'metric': 'G1-final-checkpoint-independent', 'verdict': 'GO',
           **{k: check[k] for k in ('sources_seen', 'updates', 'skips', 'nonfinite')},
           'checker': str(cpath.relative_to(root)), 'checker_sha256': sha(cpath),
           'public_score': None, 'delivery_GO': False}
    records.append(row)
    arm = {'checkpoint': row['checker'], 'sources_seen': check['sources_seen']}
    for panel in ('public', 'a152'):
        job = f'v26a-g1{letter}-final-{panel}-01'
        claim = next((c for c in claims if c['job'] == job), None)
        arm[panel] = ({k: claim.get(k) for k in ('job', 'account', 'status',
            'submitted_at', 'expected_end', 'last_remote_status')} if claim else
            {'job': job, 'status': 'NOT_YET_CLAIMED'})
    apath = bus / f'C/v27C-v26a-g1{letter}-final-a152-01.json'
    if apath.exists():
        a = load(apath)
        assert a['verdict'] == 'GO' and a['samples'] == 152
        assert a['raw_child_and_parent_reexecuted'] and not a['producer_metrics_read']
        assert a['delta_unrounded'] == a['value'] - a['parent_value']
        directory = root / 'outputs/kaggle' / a['job']
        assert sha(directory / 'collected/collection.json') == a['collection_sha256']
        assert sha(directory / 'launch/plan.local.json') == a['plan_sha256']
        ar = {'time': stamp, 'session': 'V27', 'job': a['job'], 'arm': check['arm'],
              'metric': 'matched-A152-final-independent',
              **{k: a[k] for k in ('value', 'parent_value', 'delta_unrounded', 'parent_job',
                                   'samples', 'collection_sha256', 'plan_sha256', 'g1_matched_public')},
              'verdict': 'GO', 'checker': str(apath.relative_to(root)),
              'checker_sha256': sha(apath), 'final_selection': False}
        records.append(ar)
        arm['a152'].update(measurement=ar)
    arms[check['arm']] = arm
with locked(bus / 'RESULTS.jsonl'):
    old = [json.loads(line) for line in (bus / 'RESULTS.jsonl').read_text().splitlines() if line.strip()]
    with (bus / 'RESULTS.jsonl').open('a') as stream:
        for row in records:
            if not any(r.get('job') == row['job'] and r.get('metric') == row['metric'] for r in old):
                stream.write(json.dumps(row) + '\n')
with locked(bus / 'A2B.json'):
    data = load(bus / 'A2B.json')
    selected = data.get('final_llm')
    wave = data.setdefault('v27_final_wave', {})
    for name, arm in arms.items():
        wave.setdefault('arms', {}).setdefault(name, {}).update(arm)
    wave.update(time=stamp, final_llm_selected=selected is not None,
        outstanding='G1e finite time-cap recovery analysis; G1f/G1g finals; final public/soup checks')
    wave['soups'] = [{k: c.get(k) for k in ('job', 'account', 'status', 'submitted_at', 'last_remote_status')}
        for c in claims if c['job'].startswith('v26a-soup-') and c.get('session') == 'V27']
    middle = bus / 'C/v27C-g1d-c1440-plans.json'
    if middle.exists():
        checked = load(middle)
        assert checked['verdict'] == 'GO'
        wave['retained_G1d_c1440'] = {'checkpoint_checker': 'outputs/handoff/v22/C/v27C-g1d-c1440-checkpoint.json',
            'plan_checker': str(middle.relative_to(root)), 'checker_sha256': sha(middle),
            'public_job': checked['public_job'], 'a152_job': checked['a152_job'],
            'selection': 'Nearest retained midpoint of c360 and c2600; fixed before its evaluation',
            'claims': [{k: c.get(k) for k in ('job', 'account', 'status', 'submitted_at', 'last_remote_status')}
                       for c in claims if c['job'] in (checked['public_job'], checked['a152_job'])]}
    diagnosis = bus / 'C/v27C-g1e-timecap-diagnosis.json'
    if diagnosis.exists():
        checked = load(diagnosis)
        assert checked['verdict'] == 'DIAGNOSIS_VERIFIED' and checked['separate_checker']
        wave['G1e_recovery_analysis'] = {**checked, 'checker': str(diagnosis.relative_to(root)),
                                        'checker_sha256': sha(diagnosis)}
    data['updated_at'] = stamp
    assert data.get('final_llm') == selected
    atomic_json(bus / 'A2B.json', data)
print(json.dumps({'time': stamp, 'checked_arms': list(arms),
                  'a152_jobs': [r['job'] for r in records if r['metric'].startswith('matched')],
                  'final_selection_changed': False, 'public_budget_changed': False}))

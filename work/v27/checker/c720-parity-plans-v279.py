"""Independently decode C720 qualification notebooks and all source/config bindings."""
import ast
import base64
import hashlib
import json
import subprocess
import sys
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
ship = root / '.worktrees/ship'
sys.path[:0] = [str(ship / 'scripts'), str(ship / 'src')]
from v24_release_qualification import execution_policy
from v26_release_config import runtime_selection
from v26_release_weights import MATCHED

from lifemate.run_io import atomic_json

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
bus = root / 'outputs/handoff/v22'
work = root / 'outputs/release/v27-g1d-c720/qualification-v279'
source = work / 'source'
release = load(source / 'release.json')
assert release['status'] == 'qualification'
c2 = load(bus / 'C/v27C-controller-freeze.json')
assert c2['verdict'] == 'GO'
vk2 = load(bus / 'C/v27C-VK2-source.json')
assert vk2['verdict'] == 'GO'
for name,pin in vk2['source_sha256'].items():
    if not name.startswith('tests/'):
        assert sha(source/'package'/name) == pin
assert release['source_commit'] != c2['source_commit']
assert c2['controller_commit'] == release['controller_commit']
export_path = root / '.worktrees/lb/work/v27lb/exports/v27lb-g1d-c720-merge-01/collected/release/release.json'
exported = load(export_path)
assert release['weights_export_sha256'] == sha(export_path)
assert release['models'] == exported['models']
assert all(release[key] == exported[key] for key in MATCHED)
scored = load(bus / 'LB2A.json')
assert scored['candidate_job'] == 'v27lb-g1d-c720-public-01' and scored['export_status'] == 'GO'
assert scored['sha256'] == release['reference_public_sha256'] and scored['public_score'] == 58.33
assert sha(root / scored['file']) == release['reference_public_sha256']
export_check = load(bus / 'C/v27C-v27lb-g1d-c720-merge-01-export-metadata.json')
assert export_check['verdict'] == 'GO' and export_check['separate_checker']
assert export_check['release_sha256'] == sha(export_path)
selected = runtime_selection(source, release, require_models=False)['controller']
assert selected['recover_empty_search'] and selected['date_table']
assert selected['max_recovery_calls'] == 3 and not selected['untranslated_fallback']
assert execution_policy(qualification_only=True, qualification_watchdog=50) == (50, 0)
assert execution_policy(qualification_only=True, qualification_watchdog=30) == (30, 27)
full_log = root / 'work/v27/vk2-full-r02.log'
ruff_log = root / 'work/v27/vk2-ruff-tracked-r02.log'
assert 'Ran 2199 tests' in full_log.read_text() and 'OK (skipped=48)' in full_log.read_text()
assert ruff_log.read_text().strip() == 'All checks passed!'
report_jobs = []
for mode, shard, seconds, cap in [('p50',0,50,10800),('p50',1,50,10800),
                                  ('p30',0,30,10800),('p30',1,30,10800),('notebook',0,50,10800)]:
    job = f'v27b-c720-{mode}-p{shard}-01'
    nb = load(work / (job + '.ipynb'))
    assert len(nb['cells']) == 1 and not nb['cells'][0]['outputs']
    code = ''.join(nb['cells'][0]['source'])
    tree = ast.parse(code)
    assignments = {n.targets[0].id: n.value for n in tree.body
                   if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
    encoded = ast.literal_eval(assignments['payload'].args[0].args[0].args[0])
    payload = json.loads(zlib.decompress(base64.b64decode(encoded, validate=True)))
    plan = ast.literal_eval(assignments['plan'])
    assert plan == load(work / (job + '.plan.json'))
    assert (plan['job'], plan['mode'], plan['shard'], plan['seconds']) == (job,mode,shard,seconds)
    assert not plan['training'] and plan['hard_wall_seconds'] == cap
    assert plan['physical_gpu_hour_cap'] == cap / 1800
    assert plan['D_controller_freeze_required'] and not plan['preparation_only']
    assert plan['authorization'] == 'USER-APPROVED v26-B'
    assert plan['qualified_release_sha256'] == sha(source / 'release.json')
    assert plan['reused_model_release_sha256'] == sha(export_path)
    assert plan['source_commit'] == release['source_commit']
    assert payload['release'].encode() == (source / 'release.json').read_bytes()
    packed = ship / 'kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
    assert sha(packed) == payload['baseline_plan_sha256']
    baseline = json.loads(zlib.decompress(packed.read_bytes()))
    for name, pin in release['source_sha256'].items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        raw = payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline['files'][name.removeprefix('package/')], validate=True)
        assert hashlib.sha256(raw).hexdigest() == pin
        assert (source / name).read_bytes() == (work / 'roundtrip' / name).read_bytes() == raw
        if name.startswith(('package/src/', 'package/scripts/')):
            assert raw == subprocess.check_output(['git','show',release['source_commit']+':'+name[8:]],cwd=root)
    report_jobs.append({'job': job, 'plan_sha256': sha(work / (job + '.plan.json')),
        'notebook_sha256': sha(work / (job + '.ipynb')), 'hard_wall_seconds': cap})
receipt = load(work / 'receipt.json')
assert {x['job'] for x in report_jobs} == {x['job'] for x in receipt['jobs']}
for item in report_jobs:
    expected = next(x for x in receipt['jobs'] if x['job'] == item['job'])
    assert all(expected[k] == item[k] for k in ('plan_sha256','notebook_sha256'))
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'verdict': 'GO', 'scope': 'Launch plan bindings only, conditional on recorded freeze and fresh locked live admission.',
    'jobs': report_jobs, 'source_release_sha256': sha(source / 'release.json'),
    'source_commit': release['source_commit'], 'controller_commit': release['controller_commit'],
    'source_files_independently_decoded': len(release['source_sha256']),
    'C2_sha256': sha(bus / 'C/v27C-controller-freeze.json'),
    'preparation_receipt_sha256': sha(work / 'receipt.json'),
    'full_tests': 2199, 'skipped':48, 'ruff':'PASS',
    'full_tests_log_sha256':sha(full_log),'ruff_log_sha256':sha(ruff_log),
    'producer_metrics_read':False, 'separate_checker':True,
    'P50_or_P30_approved':False,'image_approved':False}
out = bus / 'C/v27C-c720-parity-plans-v279.json'
assert not out.exists()
atomic_json(out, report)
print(json.dumps({'verdict':'GO','jobs':len(report_jobs),'source_files':len(release['source_sha256'])}))

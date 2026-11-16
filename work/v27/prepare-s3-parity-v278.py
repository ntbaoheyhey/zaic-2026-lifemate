"""Prepare exact S3 qualification transports; launch requires the scheduled C2 freeze."""
import copy
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src')]
from lifemate.run_io import atomic_json
from v20_g1_evaluate import verify_files
from v24_release_prepare import notebook, overlay, restore
from v22_release_guideline import write_files
from v26_release_config import runtime_selection
from v26_release_weights import MATCHED, bind_export

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
bus = root / 'outputs/handoff/v22'
selection = load(root / 'work/v27/freeze/selection.json')
assert selection['commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
assert selection['source_commit'] == '17eec84a224f483098595f5c8980c68b47afcb65'
prior_dir = root / 'outputs/release/v26-s2-pre/proof1-pre-v27/proof1'
prior = load(prior_dir / 'release.json')
verify_files(prior_dir, prior['source_sha256'])
export_path = root / 'outputs/release/v27-s3/weights-export-context/release.json'
exported = load(export_path)
check = load(bus / 'C/v27C-S3-local-weights.json')
assert check['verdict'] == 'GO' and sha(export_path) == check['release_sha256']
best = load(bus / 'A2B.json')['best_llm_now']
assert best['public_score'] == 57.65 and best['checkpoint'] == 'G1d-c360'
assert exported['reference_public_sha256'] == best['public_sha256']
assert exported['checkpoint_spec_sha256'] == best['spec_sha256']
work = root / 'outputs/release/v27-s3/qualification-preparation-v278'
assert not work.exists()
source = work / 'source'
source.mkdir(parents=True)
release = copy.deepcopy(prior)
for field in ('models', 'weights_export_sha256', 'controller_frozen', 'provisional_D_commit'):
    release.pop(field, None)
release.update(status='source-only', reference_public_sha256=best['public_sha256'],
    reference_status='G1d-first-c360-scored57.65-exact-reference',
    controller_commit=selection['commit'],
    training_reproduction='complete-G1d-reproduction-dossier-required-before-seal')
for field in MATCHED:
    release[field] = copy.deepcopy(exported[field])
release['source_commit'] = subprocess.check_output(['git','rev-parse','HEAD'],cwd=root/'.worktrees/ship',text=True).strip()
assert release['source_commit'] != selection['source_commit']
for name in release['source_sha256']:
    p = source / name
    p.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(prior_dir / name, p)
ship = root / '.worktrees/ship'
review = load(bus / 'C/v27C-VK2-source.json')
assert review['verdict'] == 'GO'
subprocess.run(['git','diff','--quiet','HEAD','--','scripts','src'],cwd=ship,check=True)
names = subprocess.check_output(['git','ls-files','scripts/*.py','src/*.py'],cwd=ship,text=True).splitlines()
for name in names:
    raw = subprocess.check_output(['git','show',release['source_commit']+':'+name],cwd=ship)
    target = source / 'package' / name
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(raw)
    release['source_sha256']['package/'+name] = sha(target)
for name, pin in review['source_sha256'].items():
    if not name.startswith('tests/'):
        assert sha(source/'package'/name) == pin
for name in write_files(source):
    release['source_sha256'][name] = sha(source/name)
config = load(root / 'work/v27/freeze/G1.json')
atomic_json(source / 'config/controller.json', config)
release['source_sha256']['config/controller.json'] = sha(source / 'config/controller.json')
release = bind_export(release, exported, sha(export_path))
atomic_json(source / 'release.json', release)
selected = runtime_selection(source, release, require_models=False)
assert selected['controller']['recover_empty_search'] and selected['controller']['date_table']
assert not selected['controller']['untranslated_fallback']
assert selected['controller']['max_recovery_calls'] == 3
assert (selected['controller']['timeout'], selected['controller']['soft_deadline_seconds']) == (30, 27)
verify_files(source, release['source_sha256'])
baseline = root / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01'
pre = load(baseline / 'cpu-preflight.json')
packed = baseline / 'input/p0-plan.zlib'
payload = overlay(source, packed, pre['shards'][0]['packed_sha256'])
roundtrip = work / 'roundtrip'
assert restore(payload, packed, roundtrip) == release
assert (source / 'release.json').read_bytes() == (roundtrip / 'release.json').read_bytes()
verify_files(roundtrip, release['source_sha256'])
proof = load(root / 'outputs/release/v26-s2-pre/proof1-pre-v27/v27b-proof1-pre-p50-p0-01.plan.json')
assignments = [('p50', 0, 'acc2', 10800), ('p50', 1, 'acc7', 10800),
               ('p30', 0, 'acc4', 10800), ('p30', 1, 'acc15', 10800),
               ('notebook', 0, 'acc10', 5400)]
jobs = []
for mode, shard, account, cap in assignments:
    job = f'v27b-s3-{mode}-p{shard}-02'
    plan = copy.deepcopy(proof)
    plan.update(source_commit=release['source_commit'], job=job, mode=mode, shard=shard, seconds=30 if mode == 'p30' else 50,
        hard_wall_seconds=cap, physical_gpu_hour_cap=cap / 1800,
        qualified_release_sha256=sha(source / 'release.json'),
        reused_model_release_sha256=sha(export_path),
        D_controller_freeze_required=True,
        v27_authorization='codex-v27-single.md v27.8 VK2/V7 S3 G1d-first')
    atomic_json(work / (job + '.plan.json'), plan)
    atomic_json(work / (job + '.ipynb'), notebook(payload, plan))
    jobs.append({'job': job, 'mode': mode, 'shard': shard, 'account': account,
        'wall_cap_hours': cap / 3600,
        'plan_sha256': sha(work / (job + '.plan.json')),
        'notebook_sha256': sha(work / (job + '.ipynb')),
        'notebook_bytes': (work / (job + '.ipynb')).stat().st_size})
old = load(root / 'outputs/release/v26-s2-pre/proof1-pre-v27/receipt.json')
claims = load(root / 'outputs/handoff/kaggle-claims.json')['claims']
export_claim = next(c for c in claims if c['job'] == 'v27b-g1d-first-merge-01')
assert export_claim['status'] == 'done' and export_claim['notebook_version'] == 1
receipt = {'time': stamp, 'status': 'CPU_PREPARED_REQUIRE_C2_FREEZE_AND_PLAN_CHECK',
    'source_commit': release['source_commit'], 'controller_commit': selection['commit'],
    'source_release_sha256': sha(source / 'release.json'),
    'source_files': len(release['source_sha256']), 'jobs': jobs,
    'datasets': old['datasets'], 'kernels': [export_claim['kernel_slug']],
    'freeze_selection_sha256': sha(root / 'work/v27/freeze/selection.json'),
    'reference_public_sha256': best['public_sha256'], 'public_score': 57.65,
    'new_training': False, 'new_data_upload': False, 'weights_copied': False,
    'GPU_started': False, 'source_roundtrip_identical': True,
    'scope': 'Exact inference source/config for P50, P30 and notebook equality. Full training dossier attaches before production seal without changing inference pins.'}
atomic_json(work / 'receipt.json', receipt)
print(json.dumps({'status': receipt['status'], 'source_files': receipt['source_files'], 'jobs': jobs}))

"""Stage C21-013 beside original S1; reuse exact weights and retain every old receipt."""
import copy
import json
import os
import shutil
import subprocess
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, locked, now, sha
from v20_g1_evaluate import verify_files
from v24_release_prepare import notebook, overlay
from v22_release_reproduction import verify

OLD = Path('outputs/release/v24-solution1')
ROOT = Path('outputs/release/v24-solution1-c21-013')
CHANGED = ['package/src/lifemate/native_agent.py', 'package/scripts/v24_release_worker.py']


def main():
    assert not ROOT.exists(), 'Preserve any earlier corrected staging'
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'src', 'scripts'], check=True)
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    assert shutil.disk_usage(OLD).free / 2**30 > 100
    original_pin = sha(OLD / 'context/release.json')
    old = load(OLD / 'context/release.json')
    prior_path = Path('outputs/kaggle/v24b-s1-merge-01/collected/release/release.json')
    prior = load(prior_path)
    assert old['status'] == prior['status'] == 'qualification'
    assert old['models'] == prior['models']
    assert old['source_commit'] == prior['source_commit'] != commit
    tests = Path('work/v24b/s1-deadline-fix-full-unittest.log').read_text()
    assert '\nOK (skipped=' in tests and 'FAILED' not in tests
    assert Path('work/v24b/s1-deadline-fix-ruff.log').read_text().strip() == 'All checks passed!'
    with locked(BUS / 'B-NOW.md'):
        p = BUS / 'B-NOW.md'; lines = p.read_text().splitlines()
        lines[3] = 'Current action: stage corrected S1 beside original; exact weights reused; fresh full634 paired qualification required.'
        lines[-1] = 'Updated: ' + now().isoformat(); p.write_text('\n'.join(lines) + '\n')
    ROOT.mkdir()
    context = ROOT / 'context'
    shutil.copytree(OLD / 'context', context,
                    ignore=shutil.ignore_patterns('models', '__pycache__', '*.pyc'))
    # Hard links avoid a duplicate local 12GB model export. These files are read-only inputs.
    shutil.copytree(OLD / 'context/package/models', context / 'package/models', copy_function=os.link)
    current, qualified = copy.deepcopy(old), copy.deepcopy(prior)
    # Documentation was completed after the original merge. Qualification needs
    # only inference pins; the sealed context retains C's full verified dossier.
    qualified['source_sha256'] = {name: pin for name, pin in qualified['source_sha256'].items()
                                  if not name.startswith('training_code/')}
    for record in (current, qualified):
        record['source_commit'] = commit
        for name in CHANGED:
            source = Path(name.removeprefix('package/'))
            record['source_sha256'][name] = sha(source)
    for name in CHANGED:
        shutil.copyfile(name.removeprefix('package/'), context / name)
    atomic_json(context / 'release.json', current)
    verify_files(context, current['source_sha256'])
    verify(context, current)
    qualification = ROOT / 'qualification-context'
    qualification.mkdir()
    for name, pin in qualified['source_sha256'].items():
        assert sha(context / name) == pin
        target = qualification / name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(context / name, target)
    atomic_json(qualification / 'release.json', qualified)
    verify_files(qualification, qualified['source_sha256'])
    base = Path('kaggle/jobs/v23b-f5-c1646-wpm-all-public-01')
    packed = base / 'input/p0-plan.zlib'
    packed_pin = load(base / 'cpu-preflight.json')['shards'][0]['packed_sha256']
    payload = overlay(qualification, packed, packed_pin)
    prior_job = load('kaggle/jobs/v24b-s1-p50-p0-01/cpu-preflight.json')
    jobs = []
    for mode, shard in [('paired', 0), ('paired', 1), ('notebook', 0)]:
        job = f'v24b-s1-c21-013-{mode}-p{shard}-01'
        folder = Path('kaggle/jobs') / job
        assert not folder.exists(), 'Never overwrite a prepared job'
        (folder / 'kernel').mkdir(parents=True)
        plan = {**prior_job['plan'], 'mode': mode, 'job': job, 'source_commit': commit,
                'shard': shard, 'seconds': 50, 'hard_wall_seconds': 14400,
                'physical_gpu_hour_cap': 8,
                'qualified_release_sha256': sha(qualification / 'release.json'),
                'reused_model_release_sha256': sha(prior_path)}
        transport = notebook(payload, plan)
        atomic_json(folder / 'kernel/notebook.ipynb', transport)
        pre = {'status': 'PREPARED_CORRECTED_FROZEN_SOURCE', 'time': now().isoformat(),
               'job': job, 'source_commit': commit, 'plan': plan,
               'notebook_sha256': sha(folder / 'kernel/notebook.ipynb'),
               'datasets': prior_job['datasets'], 'kernels': prior_job['kernels'],
               'new_data_upload_required': False, 'release_root': str(ROOT),
               'same_device_full_shard_pair': mode == 'paired',
               'original_failed_evidence_retained': True}
        atomic_json(folder / 'cpu-preflight.json', pre)
        jobs.append({'job': job, 'bytes': (folder / 'kernel/notebook.ipynb').stat().st_size})
    assert sha(OLD / 'context/release.json') == original_pin
    receipt = {'time': now().isoformat(), 'source_commit': commit, 'finding': 'C21-013',
               'original_source_commit': old['source_commit'], 'original_context_unchanged': True,
               'changed_files': {name: current['source_sha256'][name] for name in CHANGED},
               'models_unchanged': True, 'models_hardlinked_locally': True,
               'context': str(context), 'qualified_release': str(qualification / 'release.json'),
               'qualified_release_sha256': sha(qualification / 'release.json'),
               'reused_model_release_sha256': sha(prior_path), 'jobs': jobs,
               'full_suite_log_sha256': sha('work/v24b/s1-deadline-fix-full-unittest.log'),
               'ruff_log_sha256': sha('work/v24b/s1-deadline-fix-ruff.log'),
               'gpu_parity_pass': False, 'sealed': False}
    atomic_json(ROOT / 'source-correction.json', receipt)
    with locked(BUS / 'B2C.json'):
        d = load(BUS / 'B2C.json'); d['s1_corrected_frozen_source'] = {**receipt,
            'request': 'Independently recheck C21-013 and deadline cases on this exact corrected context. Original source/receipts retained; fresh full634 paired GPU parity and notebook pending. No tar GO.'}
        d['updated'] = now().isoformat(); atomic_json(BUS / 'B2C.json', d)
    (ROOT / 'STATE.md').write_text('# S1 C21-013 correction\n\nOriginal S1 context and failed receipts remain immutable.\nSource: ' + commit + '\nSame exact F5-c1646 alpha1 and WPL all5036e4 weights, greedy ASR,27s internal/30s hard.\nPrepared two full317-row same-device P50/P30 pairs and one notebook317; no GPU launch yet.\nNo seal before full634 P50/P30 gate, notebook equality, CPU smoke, archive integrity and C GO.\n')
    print(json.dumps({'source_commit': commit, 'root': str(ROOT), 'jobs': jobs}))


if __name__ == '__main__':
    main()

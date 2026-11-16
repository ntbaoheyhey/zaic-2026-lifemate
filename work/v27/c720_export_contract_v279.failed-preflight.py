"""Read-only c720 export bindings shared by separate intake and checker steps."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / p) for p in ('.worktrees/ship/scripts', '.worktrees/ship/src')]
from v24_release_collect import merge_contract

JOB = 'v27lb-g1d-c720-merge-01'
BASE = ROOT / 'outputs/release/v27-g1d-c720'
REMOTE = ROOT / '.worktrees/lb/work/v27lb/exports' / JOB
BUS = ROOT / 'outputs/handoff/v22'
CHECK = BUS / 'C' / f'v27C-{JOB}-export-metadata.json'
LOCAL = BASE / 'local-export-v279'
ASR = ROOT / 'outputs/release/v26-s2-pre/context-v279/package/models/asr'
load = lambda p: json.loads(p.read_text())

def sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

def evidence():
    proposal = load(BUS / 'LB2A.json')
    assert proposal['candidate_job'] == 'v27lb-g1d-c720-public-01'
    assert proposal['export_status'] == 'GO', 'B must publish verified export GO first'
    assert proposal['export_job'] == JOB and proposal['checker'] == 'GO'
    intake = load(BUS / 'C/v27C-c720-intake-v279.json')
    assert intake['verdict'] == 'GO' and intake['separate_checker']
    assert proposal['sha256'] == intake['public_sha256']
    assert sha(ROOT / proposal['file']) == proposal['sha256']
    assert proposal['public_score'] == 58.33 and proposal['timeouts50'] <= 1 and proposal['t4_slow'] <= 70
    check = load(CHECK)
    assert check['verdict'] == 'GO' and check['separate_checker'] and check['job'] == JOB
    collected = REMOTE / 'collected'
    terminal = load(collected / 'terminal.json')
    assert terminal['job'] == JOB and terminal['remote_status'] == 'COMPLETE'
    assert terminal['notebook_version'] == 1 and not terminal['weights_downloaded']
    assert terminal['kernel_slug'] == proposal['export_kernel']
    assert sha(collected / 'terminal.json') == check['terminal_sha256']
    for name, pin in terminal['files_sha256'].items():
        path = collected / name
        assert path.resolve().is_relative_to(collected.resolve()) and not path.is_symlink()
        assert sha(path) == pin
    plan = load(REMOTE / 'plan.local.json')
    preflight = load(REMOTE / 'preflight.json')
    plan_check = load(BUS / 'C' / f'v27C-{JOB}-plan.json')
    assert plan_check['verdict'] == 'GO' and plan_check['job'] == JOB
    for name, key in [('notebook.ipynb', 'notebook_sha256'), ('plan.local.json', 'plan_sha256'),
                      ('source/release.json', 'source_release_sha256'), ('preflight.json', 'preflight_sha256')]:
        assert sha(REMOTE / name) == plan_check[key]
    assert sha(REMOTE / 'plan.local.json') == check['plan_sha256']
    source = load(REMOTE / 'source/release.json')
    qualified = load(collected / 'release/release.json')
    result, runtime = load(collected / 'merge-result.json'), load(collected / 'runtime.json')
    size = merge_contract(source, qualified, result, runtime)
    assert sha(collected / 'release/release.json') == result['release_sha256'] == check['release_sha256']
    spec, provenance = plan['spec'], result['provenance']
    assert spec['job'] == 'v26a-g1d-final-01'
    assert spec['checkpoint_record_sha256'] == proposal['checkpoint']['checkpoint_record_sha256']
    assert source['checkpoint_spec_sha256'] == intake['spec_sha256'] == preflight['spec_sha256']
    assert source['reference_public_sha256'] == proposal['sha256']
    assert provenance['base_files_sha256'] == spec['base_sha256'] == check['base_files_sha256']
    assert provenance['adapter_files_sha256'] == spec['adapter_sha256'] == check['adapter_files_sha256']
    assert provenance['checkpoint_spec_sha256'] == source['checkpoint_spec_sha256']
    assert provenance['canonical_spec_sha256'] == hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    assert provenance['alpha'] == 1 and provenance['inference_transform'] == 'untied-merge-cache-i10'
    merge_path = collected / 'release/package/models/llm/merge-receipt.json'
    assert sha(merge_path) == provenance['merge_receipt_sha256'] == qualified['models']['llm']['files_sha256']['merge-receipt.json']
    merge = load(merge_path)
    assert merge['alpha'] == 1 and merge['embedding']['unchanged'] is True
    assert 'soup_second' not in provenance and 'soup' not in merge['embedding']
    wall = load(collected / 'wall-result.json')
    assert wall['exit_code'] == 0 and wall['hard_wall_seconds'] == 3600 and wall['physical_gpu_hour_cap'] == 2
    expected = {'release/package/models/' + model + '/' + name: count
                for model, record in qualified['models'].items() for name, count in record['files_bytes'].items()}
    assert expected == {n: s for n, s in terminal['remote_files_bytes'].items() if n.startswith('release/package/models/')}
    assert size == check['model_bytes'] and qualified['models'] == check['models']
    return qualified, terminal, {'export_checker_sha256': sha(CHECK),
        'terminal_sha256': sha(collected / 'terminal.json'), 'release_sha256': sha(collected / 'release/release.json'),
        'plan_sha256': sha(REMOTE / 'plan.local.json'), 'model_bytes': size, 'public_sha256': proposal['sha256']}

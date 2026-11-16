"""Prepare a speculative private inference export; never start or load a model."""
import argparse
import base64
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
sys.path[:0] = [str(ROOT / p) for p in ('scripts', '.worktrees/ship/scripts', 'src')]
from v20_g1_evaluate import verify_files
from v24_release_prepare import notebook, overlay, restore
from v26a_public_results import public_evidence

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
write = lambda p, obj: Path(p).write_text(json.dumps(obj, indent=2) + '\n')
MERGE_SOURCES = ['scripts/v20_g1_evaluate.py', 'scripts/v208_merge_probe.py',
                 'scripts/v20_model_download.py', 'scripts/v208_g1_eval_worker.py',
                 'src/lifemate/backends.py', 'src/lifemate/cuda_cache.py']


def prepare(public_job, job, account):
    lanes = load(ROOT / 'outputs/handoff/v22/LANES.json')
    assert account in lanes['lanes']['B']['accounts']
    assert job.startswith('v27lb-') and job.endswith('-merge-01')
    assert shutil.disk_usage(ROOT).free >= 95 * 2**30
    public, _, spec, collected = public_evidence(ROOT, public_job, g1=True)
    binding_path = ROOT / 'outputs/handoff/v22/C' / ('v27C-' + public_job + '-delivery-v277.json')
    binding = load(binding_path)
    assert binding['verdict'] == 'GO' and binding['spec'] == spec
    assert sha(ROOT / binding['file']) == binding['sha256']
    assert binding['counters']['timeouts_at_50s'] <= 1
    assert binding['counters']['samples_over_27_5s_on_t4'] <= 70
    assert binding['A152']['delta'] >= -1
    baseline_path = ROOT / 'outputs/release/v27-s3/weights-preparation-r02/source'
    baseline = load(baseline_path / 'release.json')
    verify_files(baseline_path, baseline['source_sha256'])
    work = HERE / 'exports' / job
    assert not work.exists(), 'Preserve existing prepared export'
    context = work / 'source'
    context.mkdir(parents=True)
    release = copy.deepcopy(baseline)
    for name in release['source_sha256']:
        target = context / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(baseline_path / name, target)
    names = MERGE_SOURCES + (['scripts/v23_soup.py', 'scripts/wiseft_audio.py'] if 'soup' in spec else [])
    for name in names:
        raw = base64.b64decode(public['files'][name], validate=True)
        assert hashlib.sha256(raw).hexdigest() == public['pins'][name]
        target = context / 'package' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        release['source_sha256']['package/' + name] = public['pins'][name]
    if 'soup' in spec:
        target = context / 'package/scripts/v27lb_export_worker.py'
        shutil.copyfile(HERE / 'export_remote.py', target)
        release['source_sha256']['package/scripts/v27lb_export_worker.py'] = sha(target)
    release.update(checkpoint_spec_sha256=public['pins']['spec.json'],
                   reference_public_sha256=binding['sha256'],
                   training_reproduction='speculative-inference-export-only; lane A owns final dossier and parity',
                   v27lb_export={'public_job': public_job, 'session': 'V27LB',
                                 'measured_merge_sources': names, 'final_image': False})
    write(context / 'release.json', release)
    plan = load(ROOT / 'outputs/release/v27-s3/weights-preparation-r02/plan.local.json')
    plan.update(job=job, policy='v27.9-B2', spec=spec, session='V27LB',
                v27_authorization='codex-v27-B.md B2 speculative export')
    assert plan['model'] == public['model']
    assert plan['asr']['files_sha256'] == spec['asr_sha256']
    base = ROOT / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01'
    packed = base / 'input/p0-plan.zlib'
    payload = overlay(context, packed, load(base / 'cpu-preflight.json')['shards'][0]['packed_sha256'])
    nb = notebook(payload, plan)
    if 'soup' in spec:
        code = ''.join(nb['cells'][0]['source'])
        needle = "root/'package/scripts/v24_release_worker.py'"
        assert code.count(needle) == 1
        code = code.replace(needle, "root/'package/scripts/v27lb_export_worker.py'")
        compile(code, '<soup-inference-export>', 'exec')
        nb['cells'][0]['source'] = code.splitlines(True)
    write(work / 'notebook.ipynb', nb)
    write(work / 'plan.local.json', plan)
    assert (work / 'notebook.ipynb').stat().st_size < 1_000_000
    assert restore(payload, packed, work / 'roundtrip') == release
    verify_files(work / 'roundtrip', release['source_sha256'])
    claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
    specs = [spec] + ([spec['soup']['second']] if 'soup' in spec else [])
    kernels = []
    for item in specs:
        claim = next(c for c in claims if c['job'] == item['job'])
        assert claim['status'] == 'done' and claim['notebook_version'] == 1
        kernels.append(claim['kernel_slug'])
    pre = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
           'status': 'CPU_PREPARED_AWAIT_SEPARATE_CHECKER', 'job': job,
           'public_job': public_job, 'public_sha256': binding['sha256'], 'public_score': None,
           'account': account, 'session': 'V27LB', 'training': False,
           'plan_sha256': sha(work / 'plan.local.json'), 'notebook_sha256': sha(work / 'notebook.ipynb'),
           'source_release_sha256': sha(context / 'release.json'),
           'binding_receipt': str(binding_path.relative_to(ROOT)), 'binding_sha256': sha(binding_path),
           'collection_sha256': sha(collected / 'collection.json'), 'kernels': kernels,
           'datasets': load(ROOT / 'outputs/release/v27-s3/weights-preparation-r02/preflight.json')['datasets'],
           'wall_cap_hours': 1, 'physical_gpu_hour_cap': 2, 'weights_downloaded': False,
           'selection': 'B2 fallback priorities pending actual public scores; no promotion'}
    write(work / 'preflight.json', pre)
    print(json.dumps({k: pre[k] for k in ('job', 'public_job', 'status', 'account')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('public_job')
    parser.add_argument('job')
    parser.add_argument('account')
    args = parser.parse_args()
    prepare(args.public_job, args.job, args.account)

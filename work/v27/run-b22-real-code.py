"""Measure a real weights swap; its archive never grants production qualification."""
import copy
import sys
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

MAIN = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(MAIN / 'scripts'), str(MAIN / 'outputs/handoff/v22/A/g1/operations-source-v1')]
from v25_collect import authenticate as authenticate_v27
sys.path[:0] = [str(MAIN / '.worktrees/ship/scripts'), str(MAIN / '.worktrees/ship/src')]
from lifemate.run_io import atomic_json
from v20_g1_evaluate import verify_files
from v22_release_prepare import dockerfile_recipe
from v22_release_reproduction import verify
from v24_release_collect import verify_model

S2 = Path('outputs/release/v26-s2-pre')
ROOT = S2 / 'rehearsal/b22-real-code-s1-to-f4'
S1 = Path('outputs/release/v24-solution1-c21-013/context')
EXPORT = S2 / 'weights-export-context'
DOSSIER = S2 / 'f4-dossier-attachment'
TAG = 'lifemate:v27-b22-real-code-f4-rehearsal'
RUNTIME = 'lifemate-runtime:v21-qwen3-2507'
RUNTIME_ID = 'sha256:57026284cce1d65140fb02e8bbf617a11bfd592c7031fc90244e9768f0ffca64'


def load(path):
    return json.loads(Path(path).read_text())


def now():
    return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))


def sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def space(phase, needed=95):
    free = shutil.disk_usage(S2).free / 2**30
    assert free >= needed, f'{phase}: {free:.3f}GiB below {needed}GiB'
    return free


def inspect(ref):
    return json.loads(subprocess.check_output(['docker', 'image', 'inspect', ref], text=True))[0]


def logrun(name, command, timeout=None):
    with (ROOT / name).open('x') as handle:
        subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT,
                       check=True, timeout=timeout)


def record(name, value):
    value = {'time': now().isoformat(), **value}
    atomic_json(ROOT / name, value)
    print(json.dumps({'phase': name, **{k: value[k] for k in ['time', 'status', 'elapsed_seconds', 'free_gib'] if k in value}}), flush=True)


def main():
    assert not ROOT.exists(), 'Preserve the existing attempt; diagnose before a new attempt'
    assert now().isoformat() < '2026-11-16T20:30:00+07:00'
    assert load('outputs/handoff/v22/C/v27C-S1b-final.json')['verdict'] == 'GO'
    assert Path('outputs/release/v27-s1b/handoff.json').exists(), 'B22 starts after S1b handoff'
    free = space('preflight')
    old, exported, dossier = (load(p / 'release.json') for p in [S1, EXPORT, DOSSIER])
    assert old['status'] == 'sealed' and exported['status'] == 'qualification'
    assert old['models']['asr'] == exported['models']['asr']
    assert old['models']['llm']['files_sha256'] != exported['models']['llm']['files_sha256']
    assert old['packages'] == exported['packages']
    assert sha(EXPORT / 'release.json') == 'acc50b85529feff6f6eb59546c400f058b15b44555e73ee949cf2d4917fd97c0'
    verify_files(S1, old['source_sha256'])
    verify_files(DOSSIER, dossier['source_sha256'])
    for model in ['llm', 'asr']:
        verify_model(EXPORT / 'package/models' / model, exported['models'][model])
    runtime = inspect(RUNTIME)
    assert runtime['Id'] == RUNTIME_ID and runtime['Architecture'] == 'amd64'
    probe = load('work/v26b/dependency-cache-probe.json')
    assert probe['models_exist'] is False
    audit = load(S2 / 'resume-check.json')
    for name, pin in audit['protected_files_sha256'].items():
        assert sha(name) == pin
    claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims']
                 if c['job'] == 'v26b-f4-merge-01')
    assert claim['status'] == 'done' and claim['notebook_version'] == 1
    api = authenticate_v27(MAIN, 'acc19')
    assert str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1] == 'COMPLETE'
    ROOT.mkdir(parents=True)
    record('plan.json', {
        'status': 'PREREGISTERED_TRANSPORT_REHEARSAL', 'free_gib': free,
        'controller_source_commit': old['source_commit'],
        'baseline_image_id': load(S1.parent / 'image-receipt.json')['image_id'],
        'baseline_release_sha256': sha(S1 / 'release.json'),
        'export_release_sha256': sha(EXPORT / 'release.json'),
        'runtime_image_id': RUNTIME_ID, 'image_tag': TAG,
        'source_fixed': 'Exact qualified S1 inference source and production30/27 config',
        'changed': 'LLM weights F5-c1646 to F4-c6188; corresponding model/selection/provenance metadata only',
        'scope': 'Fresh remote merged-LLM download through weights-only rebuild, offline payload verification, compressed archive, integrity, load and checksums; parity excluded.',
        'production_seal': False, 'controller_freeze': False, 'GPU_parity': False,
        'CPU_prediction_smoke': False, 'C_GO': False, 'uploadable': False,
        'dependencies_cached': True, 'training_or_merge_time_included': False,
        'target_seconds': 10800,
    })
    download = ROOT / 'fresh-download'
    download.mkdir()
    started = time.monotonic()
    start_time = now().isoformat()
    record('timer-start.json', {'status': 'DOWNLOADING_FRESH_WEIGHTS', 'started_at': start_time})
    names = ['release/package/models/llm/' + n for n in exported['models']['llm']['files_sha256']]
    pattern = '^(?:' + '|'.join(re.escape(n) for n in names) + ')$'
    token, seen = None, set()
    while True:
        _, token = api.kernels_output(claim['kernel_slug'] + '/1', str(download),
                                     file_pattern=pattern, quiet=True, force=False,
                                     page_size=100, page_token=token)
        if not token:
            break
        assert token not in seen
        seen.add(token)
    fresh = download / 'release/package/models/llm'
    verify_model(fresh, exported['models']['llm'])
    bytes_downloaded = sum((fresh / n).stat().st_size for n in exported['models']['llm']['files_sha256'])
    record('download.json', {'status': 'FRESH_WEIGHTS_VERIFIED', 'started_at': start_time,
        'elapsed_seconds': time.monotonic() - started, 'bytes': bytes_downloaded,
        'files': len(exported['models']['llm']['files_sha256']), 'cache_used': False,
        'free_gib': space('after download', 80)})
    context = ROOT / 'context'
    context.mkdir()
    pins = {n: p for n, p in old['source_sha256'].items()
            if n != 'Dockerfile' and not n.startswith(('training_code/', 'qualification/'))}
    for name in pins:
        target = context / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(S1 / name, target)
    for name, pin in dossier['source_sha256'].items():
        if name.startswith('training_code/'):
            target = context / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(DOSSIER / name, target)
            pins[name] = pin
    pending = context / 'qualification/README.md'
    pending.parent.mkdir()
    pending.write_text('B22 weights-swap timing rehearsal only. No S1 parity is inherited.\nD freeze, both B20 proofs, P30, notebook equality, CPU3 and exact-tar C GO remain pending.\nThis archive is not a submission.\n')
    pins['qualification/README.md'] = sha(pending)
    release = copy.deepcopy(old)
    release.pop('qualification', None)
    release.update(status='qualification', models=copy.deepcopy(exported['models']),
                   checkpoint_spec_sha256=exported['checkpoint_spec_sha256'],
                   reference_public_sha256=exported['reference_public_sha256'],
                   source_sha256=pins, training_reproduction=dossier['training_reproduction'])
    (context / 'Dockerfile').write_text(dockerfile_recipe())
    pins['Dockerfile'] = sha(context / 'Dockerfile')
    atomic_json(context / 'release.json', release)
    for model in ['llm', 'asr']:
        target = context / 'package/models' / model
        target.mkdir(parents=True)
        for name in release['models'][model]['files_sha256']:
            dst = target / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            if model == 'llm':
                (fresh / name).rename(dst)
            else:
                os.link(EXPORT / 'package/models/asr' / name, dst)
    verify_files(context, pins)
    verify(context, release)
    fixed = {n: p for n, p in old['source_sha256'].items()
             if n != 'Dockerfile' and not n.startswith(('training_code/', 'qualification/'))}
    assert {n: pins[n] for n in fixed} == fixed
    assert release['controller'] == old['controller']
    recipe = ROOT / 'Dockerfile.rehearsal'
    recipe.write_text(dockerfile_recipe())
    record('source-invariance.json', {'status': 'PASS', 'fixed_source_files': len(fixed),
        'fixed_source_sha256': fixed, 'controller_equal': True, 'asr_equal': True,
        'llm_changed': True, 'old_qualification_removed': True,
        'dossier_files': sum(n.startswith('training_code/') for n in pins),
        'release_sha256': sha(context / 'release.json'), 'recipe_sha256': sha(recipe),
        'recipe_note': 'Rebuild from the original CUDA runtime using the real /code recipe; inference source and dependency prefix remain unchanged.'})
    validation = Path('work/v27/requirements-copy-full.log').read_text()
    assert '\nOK' in validation, 'Full suite must pass before packaging'
    assert Path('work/v27/requirements-copy-ruff.log').read_text().strip() == 'All checks passed!'
    space('build')
    logrun('build.log', ['docker', 'build', '--pull=false', '--build-arg', 'RUNTIME_IMAGE=' + RUNTIME,
        '--platform', 'linux/amd64', '--label', 'lifemate.scope=b22-rehearsal-not-submission',
        '-f', str(recipe), '--tag', TAG, str(context)])
    image = inspect(TAG)
    assert image['Architecture'] == 'amd64' and image['Os'] == 'linux'
    assert image['Config']['Cmd'] == ['bash', '/code/predict.sh']
    assert image['RootFS']['Layers'][:len(runtime['RootFS']['Layers'])] == runtime['RootFS']['Layers']
    record('image.json', {'status': 'BUILT', 'image_id': image['Id'], 'image_tag': TAG,
        'release_sha256': sha(context / 'release.json'), 'image_bytes': image['Size'],
        'elapsed_seconds': time.monotonic() - started, 'free_gib': space('after build', 80)})
    code = '''import json,sys,pathlib
sys.path[:0]=['/code/package/scripts','/code/package/src']
from v22_release_entrypoint import verify_release
from v22_release_reproduction import verify
r=pathlib.Path('/code');d=verify_release(r,qualification_only=True);verify(r,d)
print(json.dumps({'status':'PASS','source_files':len(d['source_sha256']),'model_files':{n:len(m['files_sha256']) for n,m in d['models'].items()},'production_seal':False,'model_inference':False,'network':'none'}))
'''
    logrun('payload.log', ['docker', 'run', '--rm', '--network', 'none', '--platform',
        'linux/amd64', '--entrypoint', 'python', image['Id'], '-c', code], timeout=300)
    assert json.loads((ROOT / 'payload.log').read_text())['status'] == 'PASS'
    # Reclaim only the fresh, verified duplicate; protected canonical export remains.
    replacements = []
    for name, pin in release['models']['llm']['files_sha256'].items():
        target = context / 'package/models/llm' / name
        canonical = EXPORT / 'package/models/llm' / name
        assert sha(canonical) == pin and sha(target) == pin
        size = target.stat().st_size
        target.unlink()
        os.link(canonical, target)
        replacements.append({'path': str(target), 'bytes': size, 'sha256': pin,
                             'retained_canonical': str(canonical), 'method': 'verified-duplicate-to-hardlink'})
    record('duplicate-reclamation.json', {'status': 'PASS', 'items': replacements,
        'canonical_files_unchanged': True, 'free_gib': space('before archive')})
    k1_started = time.monotonic()
    assert not image['Config'].get('Entrypoint')
    logrun('K1-paths.log', ['docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'sh', image['Id'], '-c', 'test -d /code && test ! -L /code && test -f /code/predict.sh && test ! -L /code/predict.sh && test -f /code/predict_notebook.ipynb && test -f /code/start_jupyter.sh && test -f /code/training_code/README.md'])
    record('K1.json', {'verdict': 'PASS', 'image_id': image['Id'], 'seconds': time.monotonic()-k1_started})
    checker = MAIN / 'research/lifemate/tools/check_portal_tar.py'
    with (ROOT / 'portal-static-precheck.log').open('x') as log:
        save = subprocess.Popen(['docker','save',image['Id']], stdout=subprocess.PIPE, stderr=log)
        result = subprocess.run([sys.executable,'-I',str(checker),'-','--json',str(ROOT/'portal-static-precheck.json')], stdin=save.stdout, stdout=log, stderr=subprocess.STDOUT)
        save.stdout.close()
        assert save.wait()==0 and result.returncode==0
    assert load(ROOT/'portal-static-precheck.json')['verdict']=='PASS'
    space('after K2 before export')
    archive = ROOT / 'b22-rehearsal-NOT-FOR-SUBMISSION.tar.gz'
    temporary = archive.with_suffix('.gz.partial')
    with temporary.open('xb') as output, (ROOT / 'export.log').open('x') as log:
        save = subprocess.Popen(['docker', 'save', TAG], stdout=subprocess.PIPE, stderr=log)
        compress = subprocess.Popen(['nice', '-n', '10', 'gzip', '-1', '-c'],
                                    stdin=save.stdout, stdout=output, stderr=log)
        save.stdout.close()
        compressed_code = compress.wait()
        save_code = save.wait()
        assert compressed_code == 0 and save_code == 0
    assert temporary.stat().st_size > 1_000_000_000
    space('after archive', 80)
    logrun('gzip-test.log', ['gzip', '-t', str(temporary)])
    space('load')
    logrun('load.log', ['docker', 'load', '--input', str(temporary)])
    assert inspect(TAG)['Id'] == image['Id']
    hashes = {'md5': hashlib.md5(), 'sha256': hashlib.sha256()}
    with temporary.open('rb') as handle:
        while block := handle.read(8 * 1024 * 1024):
            for digest in hashes.values():
                digest.update(block)
    temporary.rename(archive)
    seconds = time.monotonic() - started
    for name, pin in audit['protected_files_sha256'].items():
        assert sha(name) == pin
    result = {'status': 'B22_REHEARSAL_ARCHIVE_VERIFIED', 'started_at': start_time,
        'elapsed_seconds': seconds, 'elapsed_minutes': seconds / 60,
        'target_seconds': 10800, 'target_met': seconds <= 10800,
        'archive': str(archive), 'bytes': archive.stat().st_size,
        'md5': hashes['md5'].hexdigest(), 'sha256': hashes['sha256'].hexdigest(),
        'image_id': image['Id'], 'image_tag': TAG,
        'release_sha256': sha(context / 'release.json'), 'download_bytes': bytes_downloaded,
        'gzip_test': 'PASS', 'docker_load_same_image': 'PASS', 'offline_payload': 'PASS',
        'controller_source_commit': old['source_commit'], 'fixed_controller': True,
        'ASR_unchanged': True, 'production_seal': False, 'GPU_parity': False,
        'CPU_prediction_smoke': False, 'C_GO': False, 'uploadable': False,
        'excluded': ['parity', 'training', 'adapter merge/export', 'D final freeze'],
        'scope': 'B22 timed weights swap only; the archive is integrity-sealed, not a qualified production release. It is not S2-pre or a final Docker candidate.',
        'free_gib': space('complete', 80), 'S1_protected_hashes': 'PASS'}
    logrun('portal-static-check.log', [sys.executable,'-I',str(checker),str(archive),'--json',str(ROOT/'portal-static-check.json')])
    k3=load(ROOT/'portal-static-check.json'); assert k3['verdict']=='PASS'
    k3['archive_md5']=result['md5']; k3['archive_sha256']=result['sha256']
    atomic_json(ROOT/'portal-static-check.json',k3)
    result['total_including_K1_K2_K3_seconds']=time.monotonic()-started
    result['target_with_layout_checks_met']=result['total_including_K1_K2_K3_seconds']<=10800
    result['recipe_source_commit']='17eec84a224f483098595f5c8980c68b47afcb65'
    record('result.json', result)
    (ROOT / 'CHECKSUMS.txt').write_text('MD5 ' + result['md5'] + '  ' + archive.name + '\nSHA256 ' + result['sha256'] + '  ' + archive.name + '\n')


if __name__ == '__main__':
    with (S2 / 'rehearsal/b22.lock').open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            main()
        except Exception as error:
            if ROOT.exists():
                record('failure.json', {'status': 'DIAGNOSIS_REQUIRED',
                    'type': type(error).__name__, 'error': str(error),
                    'free_gib': shutil.disk_usage(S2).free / 2**30})
            raise

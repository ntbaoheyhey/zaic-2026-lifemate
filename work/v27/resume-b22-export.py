"""Resume the diagnosed B22 archive phase without repeating download or build."""
import fcntl
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

spec = importlib.util.spec_from_file_location('b22', Path(__file__).with_name('run-b22-real-code.py'))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def main():
    root = b.ROOT
    assert not (root / 'result.json').exists()
    continuing = (root / 'resume-start.json').exists()
    if continuing:
        assert not (root / 'daemon-continuation.json').exists(), 'Diagnose any new interruption before retry'
        assert (root / 'portal-static-precheck.log').read_text() == "unexpected EOF\nFAIL: cannot read archive: ReadError('unexpected end of data')\n"
        assert b.load(root / 'K1.json')['verdict'] == 'PASS'
    failure = b.load(root / 'failure.json')
    assert failure['type'] == 'AssertionError'
    assert failure['error'] == 'before archive: 90.936GiB below 95GiB'
    assert continuing or not (root / 'K1.json').exists()
    cleanup = b.load(b.MAIN / 'work/v27/b22-cache-reclamation.json')
    assert cleanup['status'] == 'PASS'
    free = b.space('resume with archive and load allowance', 112)
    release = b.load(root / 'context/release.json')
    image_receipt = b.load(root / 'image.json')
    image = b.inspect(b.TAG)
    assert image['Id'] == image_receipt['image_id']
    assert image['Config']['WorkingDir'] == '/code'
    assert image['Config']['Cmd'] == ['bash', '/code/predict.sh']
    assert not image['Config'].get('Entrypoint')
    assert b.sha(root / 'context/release.json') == image_receipt['release_sha256']
    assert json.loads((root / 'payload.log').read_text())['status'] == 'PASS'
    assert b.load(b.MAIN / 'outputs/handoff/v22/C/v27C-S1b-final.json')['verdict'] == 'GO'
    b.verify_files(root / 'context', release['source_sha256'])
    replacements = []
    for kind, model in release['models'].items():
        b.verify_model(root / 'context/package/models' / kind, model)
        for name, pin in model['files_sha256'].items():
            target = root / 'context/package/models' / kind / name
            canonical = b.EXPORT / 'package/models' / kind / name
            assert b.sha(canonical) == pin
            assert os.path.samefile(target, canonical), (kind, name)
            if kind == 'llm':
                replacements.append({'path': str(target), 'bytes': target.stat().st_size,
                    'sha256': pin, 'retained_canonical': str(canonical),
                    'method': 'previously-completed-hardlink-reverified'})
    if continuing:
        b.record('daemon-continuation.json', {'status': 'DAEMON_RESTORED_SAME_IMAGE',
            'image_id': image['Id'], 'free_gib': free,
            'prior_failure_sha256': b.sha(root / 'resume-failure.json'),
            'interrupted_K2_log_sha256': b.sha(root / 'portal-static-precheck.log'),
            'diagnosis': 'Docker backend/API stopped at17:52:43, cutting the save stream. Restored same image; retry K2 once.',
            'download_repeated': False, 'build_repeated': False})
    else:
        b.record('resume-start.json', {'status': 'RESUME_ARCHIVE_ONLY', 'free_gib': free,
        'failure_sha256': b.sha(root / 'failure.json'),
        'cleanup_receipt': 'work/v27/b22-cache-reclamation.json',
        'cleanup_sha256': b.sha(b.MAIN / 'work/v27/b22-cache-reclamation.json'),
        'image_id': image['Id'], 'download_repeated': False, 'build_repeated': False,
            'interruption_included_in_total': True})
    if not continuing:
        b.record('duplicate-reclamation.json', {'status': 'PASS', 'items': replacements,
        'canonical_files_unchanged': True, 'reverified_after_abort': True,
        'free_gib': b.space('before archive',112)})
    timer = b.load(root / 'timer-start.json')
    start = datetime.fromisoformat(timer['time'])
    elapsed = lambda: (b.now() - start).total_seconds()
    k1_start = elapsed()
    b.logrun('K1-paths-r02.log' if continuing else 'K1-paths.log', ['docker','run','--rm','--network','none','--platform','linux/amd64',
        '--entrypoint','sh',image['Id'],'-c',
        'test -d /code && test ! -L /code && test -f /code/predict.sh && test ! -L /code/predict.sh && test -f /code/predict_notebook.ipynb && test -f /code/start_jupyter.sh && test -f /code/training_code/README.md'])
    b.record('K1-r02.json' if continuing else 'K1.json', {'verdict':'PASS','image_id':image['Id'],'seconds':elapsed()-k1_start})
    checker = b.MAIN / 'research/lifemate/tools/check_portal_tar.py'
    with (root / ('portal-static-precheck-r02.log' if continuing else 'portal-static-precheck.log')).open('x') as log:
        save = subprocess.Popen(['docker','save',image['Id']],stdout=subprocess.PIPE,stderr=log)
        check = subprocess.run([sys.executable,'-I',str(checker),'-','--json',str(root/'portal-static-precheck.json')],stdin=save.stdout,stdout=log,stderr=subprocess.STDOUT)
        save.stdout.close()
        assert save.wait() == 0 and check.returncode == 0
    assert b.load(root/'portal-static-precheck.json')['verdict']=='PASS'
    b.space('before export',112)
    b.record('export-start.json', {'status':'EXPORTING','free_gib':b.space('export',112)})
    archive = root / 'b22-rehearsal-NOT-FOR-SUBMISSION.tar.gz'
    temporary = archive.with_suffix('.gz.partial')
    with temporary.open('xb') as output, (root/'export.log').open('x') as log:
        save = subprocess.Popen(['docker','save',b.TAG],stdout=subprocess.PIPE,stderr=log)
        compress = subprocess.Popen(['nice','-n','10','gzip','-1','-c'],stdin=save.stdout,stdout=output,stderr=log)
        save.stdout.close()
        assert compress.wait()==0 and save.wait()==0
    assert temporary.stat().st_size > 1_000_000_000
    b.space('after archive',80)
    b.logrun('gzip-test.log',['gzip','-t',str(temporary)])
    b.record('load-start.json',{'status':'LOADING','free_gib':b.space('load')})
    b.logrun('load.log',['docker','load','--input',str(temporary)])
    assert b.inspect(b.TAG)['Id'] == image['Id']
    hashes={'md5':hashlib.md5(),'sha256':hashlib.sha256()}
    with temporary.open('rb') as stream:
        while block:=stream.read(8*1024*1024):
            for h in hashes.values(): h.update(block)
    temporary.rename(archive)
    protected=b.load(b.S2/'resume-check.json')
    for name,pin in protected['protected_files_sha256'].items(): assert b.sha(name)==pin
    seconds=elapsed()
    download=b.load(root/'download.json')
    result={'status':'B22_REHEARSAL_ARCHIVE_VERIFIED','started_at':start.isoformat(),
        'elapsed_seconds':seconds,'elapsed_minutes':seconds/60,'target_seconds':10800,
        'target_met':seconds<=10800,'archive':str(archive),'bytes':archive.stat().st_size,
        'md5':hashes['md5'].hexdigest(),'sha256':hashes['sha256'].hexdigest(),
        'image_id':image['Id'],'image_tag':b.TAG,'release_sha256':b.sha(root/'context/release.json'),
        'download_bytes':download['bytes'],'gzip_test':'PASS','docker_load_same_image':'PASS',
        'offline_payload':'PASS','controller_source_commit':release['source_commit'],
        'fixed_controller':True,'ASR_unchanged':True,'production_seal':False,
        'GPU_parity':False,'CPU_prediction_smoke':False,'C_GO':False,'uploadable':False,
        'excluded':['parity','training','adapter merge/export','D final freeze'],
        'scope':'B22 transport rehearsal only; interrupted build receipt reused; original wall clock includes cleanup. Not a submission.',
        'free_gib':b.space('complete',80),'S1_protected_hashes':'PASS',
        'failure_preserved_sha256':b.sha(root/'failure.json'),
        'resume_receipt_sha256':b.sha(root/'resume-start.json'),
        'recipe_source_commit':'17eec84a224f483098595f5c8980c68b47afcb65'}
    b.logrun('portal-static-check.log',[sys.executable,'-I',str(checker),str(archive),'--json',str(root/'portal-static-check.json')])
    k3=b.load(root/'portal-static-check.json');assert k3['verdict']=='PASS'
    k3.update(archive_md5=result['md5'],archive_sha256=result['sha256'])
    b.atomic_json(root/'portal-static-check.json',k3)
    result['total_including_K1_K2_K3_seconds']=elapsed()
    result['target_with_layout_checks_met']=elapsed()<=10800
    if continuing:
        result['daemon_continuation_sha256'] = b.sha(root / 'daemon-continuation.json')
    b.record('result.json',result)
    (root/'CHECKSUMS.txt').write_text('MD5 '+result['md5']+'  '+archive.name+'\nSHA256 '+result['sha256']+'  '+archive.name+'\n')


if __name__=='__main__':
    with (b.S2/'rehearsal/b22.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try: main()
        except Exception as error:
            b.record('resume-failure.json',{'status':'DIAGNOSIS_REQUIRED','type':type(error).__name__,
                'error':str(error),'free_gib':shutil.disk_usage(b.S2).free/2**30})
            raise

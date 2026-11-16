"""Save, reload and checksum one smoke-tested immutable submission image."""
import datetime
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from lifemate.run_io import atomic_json
from v20_g1_evaluate import sha

assert datetime.datetime.now().astimezone() >= datetime.datetime.fromisoformat('2026-11-14T18:00:00+07:00'), 'S1 packaging starts18:00 VN'
assert datetime.datetime.now().astimezone() < datetime.datetime.fromisoformat('2026-11-16T18:00:00+07:00'), 'No rebuild after Monday18:00'

root=Path('outputs/release/v24-solution1-c21-013').resolve()
load=lambda p:json.loads(Path(p).read_text())
image=load(root/'image-receipt.json')
assert '--stage-only' not in sys.argv, 'S1 must pass CPU smoke before export'
stage_only = False
assert image['release_sha256']==sha(root/'context/release.json')
if not stage_only:
    smoke=load(root/'cpu3-receipt.json')
    assert smoke['status']=='PASS' and smoke['image_id']==image['image_id']
    assert smoke['release_sha256']==image['release_sha256']
assert not (root/'archive-receipt.json').exists(), 'Retain the previously verified tar'
assert shutil.disk_usage(root).free/2**30>=95
archive=root/'zac2026_lifemate_v24_s1.tar.gz'
temporary=archive.with_suffix(archive.suffix+'.partial')
assert not archive.exists(), 'Preserve an existing verified archive'
staged_receipt = root/'archive-stage.json'
if staged_receipt.exists():
    staged = load(staged_receipt)
    assert staged['image_id'] == image['image_id']
    assert staged['release_sha256'] == image['release_sha256']
    assert temporary.stat().st_size == staged['bytes']
    assert sha(temporary) == staged['sha256']
else:
    assert not temporary.exists(), 'Preserve an interrupted export for inspection'
    with temporary.open('xb') as output, (root/'export.log').open('x') as log:
        current=json.loads(subprocess.check_output(['docker','image','inspect',image['image_tag']],text=True))[0]
        assert current['Id']==image['image_id']
        save=subprocess.Popen(['docker','save',image['image_tag']],stdout=subprocess.PIPE,stderr=log)
        compress=subprocess.Popen(['nice','-n','10','gzip','-1','-c'],stdin=save.stdout,stdout=output,stderr=log)
        save.stdout.close()
        compress_code=compress.wait()
        save_code=save.wait()
        assert save_code==0 and compress_code==0, 'Save/compression failed; preserve partial archive'
    assert temporary.stat().st_size>1_000_000_000
    subprocess.run(['gzip','-t',str(temporary)],check=True)
    staged = {'status':'STAGED_NOT_READY_FOR_UPLOAD',
              'time':datetime.datetime.now().astimezone().isoformat(),
              'image_id':image['image_id'],'release_sha256':image['release_sha256'],
              'bytes':temporary.stat().st_size,'sha256':sha(temporary),'gzip_test':'PASS'}
    atomic_json(staged_receipt, staged)
if stage_only:
    print(json.dumps(staged),flush=True)
    raise SystemExit(0)
assert shutil.disk_usage(root).free/2**30>=95, 'Keep80GiB after docker load'
with (root/'load-verify.log').open('x') as log:
    subprocess.run(['docker','load','--input',str(temporary)],check=True,stdout=log,stderr=subprocess.STDOUT)
restored=json.loads(subprocess.check_output(['docker','image','inspect',image['image_tag']],text=True))[0]
assert restored['Id']==image['image_id']
assert restored['Architecture']=='amd64' and restored['Os']=='linux'
checks={'md5':hashlib.md5(),'sha256':hashlib.sha256()}
with temporary.open('rb') as stream:
    while block:=stream.read(8*1024*1024):
        for digest in checks.values():digest.update(block)
temporary.rename(archive)
record={'status':'VERIFIED','time':datetime.datetime.now().astimezone().isoformat(),
        'archive':str(archive),'bytes':archive.stat().st_size,'gib':archive.stat().st_size/2**30,
        'md5':checks['md5'].hexdigest(),'sha256':checks['sha256'].hexdigest(),
        'gzip_test':'PASS','docker_load':'PASS','image_id':image['image_id'],
        'image_tag':image['image_tag'],'release_sha256':image['release_sha256'],
        'free_after_gib':shutil.disk_usage(root).free/2**30}
atomic_json(root/'archive-receipt.json',record)
(root/'CHECKSUMS.txt').write_text('MD5 '+record['md5']+'  '+archive.name+'\nSHA256 '+record['sha256']+'  '+archive.name+'\n')
print(json.dumps(record),flush=True)

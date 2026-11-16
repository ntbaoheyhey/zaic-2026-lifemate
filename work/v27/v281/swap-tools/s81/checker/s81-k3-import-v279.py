"""Independently recheck K3 and bind the exact imported s81 archive to K5's image."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[6]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s81', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from archive_config_v279 import bound_config, verify_loaded_config

repo = Path(__file__).resolve().parents[6]
out = repo/'outputs/release/v28-s81/final-build-v279'
bus = repo/'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--execute',action='store_true')
args = parser.parse_args()
required = [out/'archive-receipt.json',out/'image.json',out/'portal-static-check.json',
            bus/'C/v27C-s81-tar-independent-raw.json',bus/'C/v27C-s81-final-output-contract-v279.json']
config_path = repo / 'work/v27/archive-config-v279/s81-config.json'
missing = [str(p.relative_to(repo)) for p in required + [config_path] if not p.exists()]
if missing:
    print(json.dumps({'status':'AWAIT_ARCHIVE_AND_RAW_SCAN','missing':missing,'mutated':False,'archive_approved':False}))
    raise SystemExit(2 if args.execute else 0)
request,built,producer,raw,k5 = [load(p) for p in required]
archive_config = bound_config(config_path, raw)
assert k5['verdict'] == 'GO' and k5['separate_checker']
assert request['image_id'] == built['image_id'] == k5['image_id']
assert producer['verdict'] == 'PASS' and producer['archive_md5'] == request['md5']
assert producer['archive_sha256'] == request['sha256'] == raw['sha256']
assert raw['md5'] == request['md5'] and raw['checksums_match'] and raw['gzip_crc'] == 'PASS'
assert raw['release_file_matches'] and not raw['extra_application_files'] and not raw['missing_application_files']
assert not raw['unlisted_model_weights'] and not raw['unrecognized_blobs']
assert all(row['pass'] for row in raw['source_checks'].values()) and all(row['pass'] for row in raw['weights'].values())
archive = (repo/request['archive']).resolve()
assert archive.parent == out and archive.stat().st_size == request['bytes'] == raw['archive_bytes']
free = shutil.disk_usage(repo).free/2**30
if not args.execute:
    print(json.dumps({'status':'READY_FOR_K3_AND_IMPORT' if free>=95 else 'BLOCKED_LOAD_DISK_FLOOR',
                      'free_gib':free,'required_free_gib':95,'mutated':False,'archive_approved':False}))
    raise SystemExit
assert free>=95, 'Independent docker load requires95GiB free; preserve protected archives'
target = bus/'C/v27C-s81-k3-import-v279.json'
assert not target.exists()
k3_path = out/'checker-portal-static-check.json'
k3_log = out/'checker-portal-static-check.log'
load_log = out/'checker-docker-load.log'
assert not any(p.exists() for p in (k3_path,k3_log,load_log)), 'Preserve prior checker attempt; diagnose before retry'
before = archive.stat()
digests = {'md5':hashlib.md5(),'sha256':hashlib.sha256()}
with archive.open('rb') as stream:
    while chunk := stream.read(8*1024*1024):
        for digest in digests.values():
            digest.update(chunk)
assert all(digest.hexdigest() == request[name] for name,digest in digests.items())
tool = repo/'research/lifemate/tools/check_portal_tar.py'
with k3_log.open('x') as log:
    subprocess.run([sys.executable,'-I',str(tool),str(archive),'--json',str(k3_path)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=3600)
checked = load(k3_path)
assert checked['verdict'] == 'PASS' and not checked['errors'] and Path(checked['archive']).resolve() == archive
assert shutil.disk_usage(repo).free/2**30>=95
with load_log.open('x') as log:
    subprocess.run(['docker','load','--input',str(archive)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=3600)
assert 'Loaded image' in load_log.read_text()
image = json.loads(subprocess.check_output(['docker','image','inspect',built['image_id']]))[0]
assert image['Id'] == built['image_id'] == request['image_id'] == k5['image_id']
assert (image['Os'],image['Architecture']) == ('linux','amd64')
assert image['Config']['Cmd'] == ['bash','/code/predict.sh'] and not image['Config'].get('Entrypoint')
assert image['Config']['WorkingDir'] == '/code'
verify_loaded_config(image, archive_config)
assert shutil.disk_usage(repo).free/2**30>=80
after = archive.stat()
assert (before.st_size,before.st_mtime_ns,before.st_ino) == (after.st_size,after.st_mtime_ns,after.st_ino)
image_path = out/'checker-loaded-image.json'
with image_path.open('x') as stream:
    json.dump(image,stream,indent=2)
    stream.write('\n')
record = {'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'verdict':'GO',
          'scope':'Exact s81 archive K3 and imported image binding only; candidate content/static review and final C4 still required.',
          'archive':request['archive'],'bytes':before.st_size,'md5':request['md5'],'sha256':request['sha256'],
          'image_id':image['Id'],'release_sha256':built['release_sha256'],
          'K3_checker':'PASS','K3_checker_sha256':sha(k3_path),'raw_scan_sha256':sha(required[3]),
          'loaded_image_sha256':sha(image_path),'load_log_sha256':sha(load_log),
          'archive_config':str(config_path.relative_to(repo)),'archive_config_sha256':sha(config_path),
          'K5_checker_sha256':sha(required[4]),'all_archive_bytes_rehashed':True,
          'separate_checker':True,'model_loaded':False,'ship_approved':False,
          'free_gib_before_load':free,'script_sha256':sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(record,stream,indent=2)
    stream.write('\n')
print(json.dumps(record))

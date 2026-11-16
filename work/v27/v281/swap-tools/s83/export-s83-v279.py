import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[5]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s83', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import argparse,hashlib,json,shutil,subprocess,time,os
from pathlib import Path
from datetime import datetime
root=Path.cwd();out=root/'outputs/release/v28-s83/final-build-v279';load=lambda p:json.loads(Path(p).read_text())
parser=argparse.ArgumentParser(description='Export only the checked s83 image')
parser.add_argument('--execute',action='store_true');args=parser.parse_args()
required=[out/'image.json',out/'K1.json',root/'outputs/handoff/v22/C/v27C-s83-final-output-contract-v279.json',root/'outputs/handoff/v22/C/v27C-s83-cpu3-independent-review.json']
missing=[str(p.relative_to(root)) for p in required if not p.exists()]
if missing:
 print(json.dumps({'status':'BLOCKED_S83_EXPORT_INPUTS','missing':missing,'mutated':False}));raise SystemExit(2 if args.execute else 0)
image=load(out/'image.json')['image_id'];assert load(out/'K1.json')['verdict']=='PASS'
assert datetime.now().astimezone().isoformat() < '2026-11-16T22:00:00+07:00'
checked=load(root/'outputs/handoff/v22/C/v27C-s83-final-output-contract-v279.json')
assert checked['verdict']=='GO' and checked['image_id']==image
assert load(out.parent/'context-v279/release.json')['status']=='sealed'
cpu=load(root/'outputs/handoff/v22/C/v27C-s83-cpu3-independent-review.json')
assert cpu['verdict']=='GO' and cpu['image_id']==image
assert cpu['release_sha256']==checked['release_sha256']
assert shutil.disk_usage(root).free/2**30>=95
if not args.execute:
 print(json.dumps({'status':'READY_S83_EXPORT','mutated':False}));raise SystemExit
global_lock=root/'outputs/handoff/mac-model.lockdir'
assert not global_lock.exists()
assert not subprocess.check_output(['docker','ps','-q']).strip()
tool=root/'research/lifemate/tools/check_portal_tar.py'
assert not (out/'portal-static-precheck.json').exists(),'Keep prior evidence; diagnose before retry'
global_lock.mkdir()
(global_lock/'owner.json').write_text(json.dumps({'pid':os.getpid(),'operation':'s83-export','time':datetime.now().astimezone().isoformat()})+'\n')
lock=out/'export-active.json';lock.write_text(json.dumps({'pid':os.getpid(),'time':datetime.now().astimezone().isoformat()})+'\n')
started=time.monotonic()
try:
 with (out/'portal-static-precheck.log').open('x') as log:
  save=subprocess.Popen(['docker','save',image],stdout=subprocess.PIPE,stderr=log)
  check=subprocess.run([str(root/'.venv/bin/python'),'-I',str(tool),'-','--json',str(out/'portal-static-precheck.json')],stdin=save.stdout,stdout=log,stderr=subprocess.STDOUT)
  save.stdout.close();assert save.wait()==0;assert check.returncode==0
 assert load(out/'portal-static-precheck.json')['verdict']=='PASS'
 free=shutil.disk_usage(root).free/2**30;assert free>=95,f'Export needs95GiB; found{free}'
 tar=out/'zac2026_lifemate_v28_s83.tar.gz';partial=tar.with_suffix(tar.suffix+'.partial');assert not tar.exists() and not partial.exists()
 with partial.open('xb') as target,(out/'export.log').open('x') as log:
  save=subprocess.Popen(['docker','save',image],stdout=subprocess.PIPE,stderr=log)
  gz=subprocess.Popen(['gzip','-1','-c'],stdin=save.stdout,stdout=target,stderr=log);save.stdout.close()
  assert gz.wait()==0;assert save.wait()==0
 assert shutil.disk_usage(root).free/2**30>=80
 subprocess.run(['gzip','-t',str(partial)],check=True,timeout=3600)
 md5=hashlib.md5();sha=hashlib.sha256()
 with partial.open('rb') as f:
  for chunk in iter(lambda:f.read(8*1024*1024),b''):md5.update(chunk);sha.update(chunk)
 partial.rename(tar)
 receipt={'time':datetime.now().astimezone().isoformat(),'status':'EXPORTED_GZIP_VERIFIED','image_id':image,'archive':str(tar.relative_to(root)),'bytes':tar.stat().st_size,'md5':md5.hexdigest(),'sha256':sha.hexdigest(),'free_before_export_gib':free,'free_after_gib':shutil.disk_usage(root).free/2**30,'seconds_K2_export_gzip_hash':time.monotonic()-started}
 (out/'archive-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');(out/'CHECKSUMS.txt').write_text('MD5 '+md5.hexdigest()+'\nSHA256 '+sha.hexdigest()+'\n');print(json.dumps(receipt),flush=True)
 with (out/'portal-static-check.log').open('x') as log:
  subprocess.run([str(root/'.venv/bin/python'),'-I',str(tool),str(tar),'--json',str(out/'portal-static-check.json')],stdout=log,stderr=subprocess.STDOUT,check=True)
 report=load(out/'portal-static-check.json');assert report['verdict']=='PASS';report['archive_md5']=md5.hexdigest();report['archive_sha256']=sha.hexdigest();(out/'portal-static-check.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'K3':'PASS','seconds':report['seconds'],'md5':md5.hexdigest()}),flush=True)
finally:
 lock.unlink(missing_ok=True)
 (global_lock/'owner.json').unlink()
 global_lock.rmdir()

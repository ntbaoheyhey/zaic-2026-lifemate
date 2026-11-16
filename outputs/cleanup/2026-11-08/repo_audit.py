import os,json,pathlib,hashlib,collections,subprocess
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08';prior={};rows=[]
for p in (R/'outputs/cleanup').rglob('*hash*.json'):
 if O in p.parents:continue
 try:d=json.loads(p.read_text())
 except Exception:continue
 if isinstance(d,list):
  for x in d:
   if isinstance(x,dict) and all(k in x for k in ['path','bytes','sha256','mtime']):prior[x['path']]=x
for d,ds,fs in os.walk(R,followlinks=False):
 ds[:]=[x for x in ds if x!='.git' and not (pathlib.Path(d)/x).is_symlink()]
 for n in fs:
  p=pathlib.Path(d)/n
  if p.is_symlink():continue
  s=p.stat()
  if s.st_size<50_000_000:continue
  key=str(p.relative_to(R));x={'path':key,'bytes':s.st_size,'allocated':s.st_blocks*512,'mtime_ns':s.st_mtime_ns,'atime_ns':s.st_atime_ns,'inode':s.st_ino};old=prior.get(key,{})
  if s.st_size>=300_000_000:
   if old.get('bytes')==s.st_size and old.get('mtime')==s.st_mtime:x.update(sha256=old['sha256'],hash_source='previous cleanup; size and mtime match')
   else:
    h=hashlib.sha256()
    with p.open('rb') as f:
     for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    assert p.stat().st_mtime_ns==s.st_mtime_ns
    x.update(sha256=h.hexdigest(),hash_source='recomputed')
  rows.append(x)
(O/'repo-heavy-hashes.json').write_text(json.dumps(rows,indent=2)+'\n')
for x in sorted(rows,key=lambda x:x['bytes'],reverse=True):print(round(x['bytes']/1e9,3),x['path'],x.get('hash_source',''))

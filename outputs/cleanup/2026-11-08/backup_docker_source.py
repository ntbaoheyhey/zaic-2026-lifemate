import pathlib,subprocess,tarfile,hashlib,json,shutil,os
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08';D=O/'docker-v16-source';D.mkdir(exist_ok=True)
known={x['sha256']:x['path'] for x in json.loads((O/'repo-heavy-hashes.json').read_text()) if x.get('sha256') and x['path'].startswith('models/')}
p=subprocess.Popen(['docker','cp','ced2e75f8a728fa92a32a4da2180bcad68d14dcc018cc2d65d845ad2453d8646:/opt/lifemate','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
rows=[]
with tarfile.open(fileobj=p.stdout,mode='r|*') as t:
 for m in t:
  q=pathlib.PurePosixPath(m.name)
  assert not q.is_absolute() and '..' not in q.parts
  row={'path':m.name,'bytes':m.size,'type':m.type.decode(),'mode':m.mode,'mtime':m.mtime}
  dest=D/m.name
  if m.isdir():dest.mkdir(parents=True,exist_ok=True)
  elif m.isfile():
   h=hashlib.sha256();f=t.extractfile(m);out=None
   if m.size<50_000_000:dest.parent.mkdir(parents=True,exist_ok=True);out=dest.open('wb')
   while True:
    b=f.read(8*1024*1024)
    if not b:break
    h.update(b)
    if out:out.write(b)
   if out:out.close();os.chmod(dest,m.mode)
   row['sha256']=h.hexdigest()
   if m.size>=50_000_000:
    row['retained_source']=known.get(row['sha256']);assert row['retained_source'],row
  elif m.issym():row['link']=m.linkname
  else:raise RuntimeError(row)
  rows.append(row)
assert p.wait()==0,p.stderr.read()
(O/'docker-v16-source-manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
print('Archived source files',len(rows),'matched model weights',[(x['path'],x.get('retained_source')) for x in rows if x['bytes']>=50_000_000],flush=True)

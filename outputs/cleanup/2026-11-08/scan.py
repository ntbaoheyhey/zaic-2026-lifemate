import os,json,time,pathlib,subprocess
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08';H=pathlib.Path.home()
files=[];caches=[];repos=[];links=[];errors=[];count=0
roots=[str(H),'/private/tmp','/private/var/folders','/Users/Shared','/Applications','/Library','/opt','/usr/local']
excluded=[str(H/'Library/Mail'),str(H/'Pictures/Photos Library.photoslibrary')]
for root in roots:
 try:dev=os.stat(root).st_dev
 except OSError:continue
 for d,ds,fs in os.walk(root,followlinks=False,onerror=lambda e:errors.append(str(e))):
  ds[:]=[x for x in ds if not any((d+'/'+x)==p for p in excluded) and not x.endswith('.photoslibrary')]
  if '.git' in ds or '.git' in fs: repos.append(d)
  if '.git' in ds:ds.remove('.git')
  for x in ds[:]:
   p=d+'/'+x
   try:
    s=os.lstat(p)
    if os.path.islink(p):
     if p.startswith(str(R)):links.append({'path':p,'target':os.readlink(p)})
     ds.remove(x)
    elif s.st_dev!=dev:ds.remove(x)
    elif x in ['__pycache__','.pytest_cache','.mypy_cache','.ruff_cache','.ipynb_checkpoints','node_modules','build','dist'] or x.endswith('.egg-info') or x.startswith('.venv'):caches.append(p)
   except OSError:pass
  for n in fs:
   p=d+'/'+n
   try:
    s=os.lstat(p);count+=1
    if os.path.islink(p):
     if p.startswith(str(R)):links.append({'path':p,'target':os.readlink(p)})
     continue
    threshold=50_000_000 if p.startswith(str(R)+'/') else 500_000_000
    if s.st_size>=threshold:files.append({'path':p,'bytes':s.st_size,'allocated':s.st_blocks*512,'mtime_ns':s.st_mtime_ns,'atime_ns':s.st_atime_ns,'ino':s.st_ino,'dev':s.st_dev,'nlink':s.st_nlink})
   except OSError:pass
 for key,v in [('heavy-files',files),('cache-directories',caches),('repo-directories',repos),('symlinks',links),('scan-errors',errors)]: (O/(key+'.json')).write_text(json.dumps(v,indent=2)+'\n')
 print(root,'done; files',count,'heavy',len(files),flush=True)
print('Finished',len(files),'heavy files;',len(repos),'repositories')

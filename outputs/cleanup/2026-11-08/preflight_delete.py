import pathlib,json,subprocess,time,os,collections,csv
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08'
assert (O/'unittest-before.exit').read_text().strip()=='0'
assert json.loads((O/'tar-before.json').read_text())['md5']=='eb5b48adc6dee6e68baa821c4ddecfbd'
assert not (R/'outputs/handoff/mac-model.lockdir').exists()
assert json.loads((R/'outputs/handoff/disk-cleanup.json').read_text())['by']=='cleanup-v4'
assert not (R/'research/lifemate/V17-NOW.md').exists(),'New active version appeared; rescan required'
plan=json.loads((O/'delete-plan.json').read_text());active=(O/'active.txt').read_text().splitlines();files=[x for a in plan for x in a['files']]
assert len(files)==len(set(x['path'] for x in files))
z=subprocess.run(['git','check-ignore','--stdin','-z'],input='\0'.join(x['path'] for x in files)+'\0',capture_output=True,text=True);ignored=set(filter(None,z.stdout.split('\0')))
assert len(ignored)==len(files),[x['path'] for x in files if x['path'] not in ignored][:10]
z=subprocess.run(['lsof','-nP','-Fpn'],capture_output=True,text=True,timeout=90);opened=[];pid=None
for l in z.stdout.splitlines():
 if l.startswith('p'):pid=l[1:]
 elif l.startswith('n') and l[1:].startswith(str(R)+'/'):opened.append({'pid':pid,'path':l[1:]})
(O/'project-open-files.json').write_text(json.dumps(opened,indent=2)+'\n')
blocked=[]
for a in plan:
 path=str(R/a['path']);inuse=[x for x in opened if x['path']==path or x['path'].startswith(path+'/')]
 if inuse:blocked.append({'path':a['path'],'reason':'Open process files','open':inuse});continue
 for x in a['files']:
  p=R/x['path'];s=p.lstat()
  assert not p.is_symlink() and p.is_file() and s.st_size==x['bytes'] and s.st_mtime_ns==x['mtime_ns'],x['path']
  assert time.time()-s.st_mtime>=7200,x['path']
  assert not any(x['path']==k or x['path'].startswith(k+'/') for k in active),x['path']
 a['process_check']={'global_lsof_exit':z.returncode,'open_matches':[]}
assert not blocked,blocked
(O/'delete-plan.json').write_text(json.dumps(plan,indent=2)+'\n')
(O/'preflight-delete.json').write_text(json.dumps({'passed':True,'actions':len(plan),'files':len(files),'ignored_files':len(ignored),'open_project_files':len(opened),'checked_at':time.time()},indent=2)+'\n')
# Supplement baseline with newly clarified active paths; no payload mutation has occurred yet.
old=json.loads((O/'active-before.json').read_text())
for a in active:
 p=R/a
 if not p.exists() and not p.is_symlink():continue
 seq=[p] if p.is_file() or p.is_symlink() else (pathlib.Path(d)/f for d,ds,fs in os.walk(p,followlinks=False) for f in fs)
 for q in seq:
  n=str(q.relative_to(R))
  if n in old:continue
  if q.is_symlink():old[n]={'symlink':os.readlink(q)}
  elif q.is_file():old[n]={'bytes':q.stat().st_size,'mtime_ns':q.stat().st_mtime_ns}
(O/'active-before.json').write_text(json.dumps(old,indent=2)+'\n')
print('Preflight PASS',len(files),'ignored files; no active/recent/tracked/open collisions')

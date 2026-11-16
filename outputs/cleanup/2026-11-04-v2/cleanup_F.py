import pathlib,json,subprocess,time,hashlib,os,datetime,shlex
R=pathlib.Path.cwd();D=R/'outputs/cleanup/2026-11-04-v2';H=pathlib.Path.home()
def rel(p):
 try:return str(p.relative_to(R))
 except ValueError:return str(p).replace(str(H),'~',1)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def now():return datetime.datetime.now().astimezone().isoformat()
def keep(p,r):
 with (D/'kept.jsonl').open('a') as f:f.write(json.dumps({'path':rel(p),'reason':r})+'\n')
 print('KEEP F',rel(p),r,flush=True)
def safe(p):
 if not p.exists():return False
 fs=[x for x in p.rglob('*') if x.is_file() and not x.is_symlink()]
 if any(x.stat().st_mtime>time.time()-7200 for x in fs):keep(p,'modified within 2h');return False
 z=subprocess.run(['lsof','-nP','+D',str(p)],capture_output=True,text=True,timeout=90)
 with (D/'lsof-F.jsonl').open('a') as f:f.write(json.dumps({'path':rel(p),'rc':z.returncode,'stdout':z.stdout,'stderr':z.stderr})+'\n')
 if z.stdout.strip() or z.returncode not in [0,1]:keep(p,'open by process');return False
 return True
def tombstone(p,restore):
 fs=[x for x in p.rglob('*') if x.is_file() and not x.is_symlink()];rows=[{'path':str(f.relative_to(p)),'bytes':f.stat().st_size,'sha256':sha(f)} for f in fs];size=sum(x['bytes'] for x in rows)
 t={'path':rel(p),'bytes':size,'files':rows,'deleted_at':now(),'reason':'Unused regenerable dependencies/cache; process and 2h checks passed','restore':restore,'group':'F'}
 dst=p.with_name(p.name+'.DELETED.json');dst.write_text(json.dumps(t,ensure_ascii=False)+'\n')
 with (D/'tombstones.jsonl').open('a') as f:f.write(json.dumps(t,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
 return size
def action(p,cmd,restore):
 if not safe(p):return
 before=int(subprocess.check_output(['du','-sk',str(p)],text=True).split()[0])*1024;size=tombstone(p,restore)
 z=subprocess.run(cmd,capture_output=True,text=True);(D/('F-'+p.name+'-'+str(time.time_ns())+'.log')).write_text(z.stdout+z.stderr)
 after=int(subprocess.check_output(['du','-sk',str(p)],text=True).split()[0])*1024 if p.exists() else 0
 with (D/'actions.tsv').open('a') as f:f.write(f'{now()}\tF\t{cmd[0]}\t{rel(p)}\t{max(0,before-after)}\t{z.returncode}\n')
 print('DELETED F',rel(p),round((before-after)/2**30,3),'rc',z.returncode,flush=True)
if __name__=='__main__':
 for x in json.load(open(D/'tmp-inventory.json')):
  p=pathlib.Path(x['path']);n=p/'node_modules'
  if x['latest_mtime']>time.time()-7200:keep(p,'clone modified within 2h');continue
  if not n.exists():continue
  z=subprocess.run(['git','-C',str(p),'ls-files','node_modules'],capture_output=True,text=True)
  if z.returncode or z.stdout.strip():keep(n,'tracked files or git failure');continue
  action(n,['rm','-rf','--',str(n)],'cd '+shlex.quote(rel(p))+' && npm ci; package-lock.json retained; expected hashes in files list')
 # Current/open queue references protect venvs; old archived states are excluded.
 opened=''
 for fn in ['outputs/train-state.json','outputs/autopilot-state.json']:
  d=json.load(open(fn))
  for key in ['queue','queue_v7_1','queue_v8','cpu_jobs','running_jobs']:
   v=d.get(key,[]);seq=v.values() if isinstance(v,dict) else v if isinstance(v,list) else []
   for a in seq:
    if isinstance(a,dict) and a.get('status') not in ['done','rejected','abandoned','discarded','failed','evaluated','completed']:opened+=json.dumps(a)
 for name in ['.venv-torch-check','.venv-full','.venv-asr-reference']:
  p=R/name
  if name in opened:keep(p,'referenced by an open P/R queue');continue
  if not p.exists():continue
  py=p/'bin/python';fr=subprocess.run([str(py),'-m','pip','freeze','--all'],capture_output=True,text=True)
  if fr.returncode:keep(p,'cannot freeze exact environment');continue
  (D/(name+'-requirements.txt')).write_text(fr.stdout);(D/(name+'-pyvenv.cfg')).write_text((p/'pyvenv.cfg').read_text())
  action(p,['rm','-rf','--',str(p)],f'python3 -m venv {name} && {name}/bin/python -m pip install -r outputs/cleanup/2026-11-04-v2/{name}-requirements.txt; Python version in saved pyvenv.cfg')
 action(H/'Library/Caches/pip',['python3','-m','pip','cache','purge'],'python3 -m pip download -r project requirements; cache regenerated from PyPI; original file hashes listed')
 action(H/'Library/Caches/Homebrew',['brew','cleanup','-s','--prune=all'],'brew fetch --deps for required formulas; cache rebuilt from upstream receipts; original file hashes listed')
 # Only remove cached Playwright versions when no linked installed package still references them.
 p=H/'Library/Caches/ms-playwright';links=p/'.links';used=[]
 if links.exists():
  for f in links.iterdir():
   if f.is_file():
    target=pathlib.Path(f.read_text().strip())
    if target.exists():used.append(str(target))
 if used:keep(p,'installed Playwright packages still reference cache: '+str(used))
 else:action(p,['rm','-rf','--',str(p)],'npx playwright install; browser versions from original hashes/manifest')

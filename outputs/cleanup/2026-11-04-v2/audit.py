import os,sys,json,pathlib,subprocess,time,hashlib,re,datetime
R=pathlib.Path.cwd();D=R/'outputs/cleanup/2026-11-04-v2';OLD=R/'outputs/cleanup/2026-11-04/run-1448'
def save(n,x): (D/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def run(cmd):return subprocess.run(cmd,text=True,capture_output=True)
def files(p):
 if p.is_file():return [p]
 return [a for a in p.rglob('*') if a.is_file() and not a.is_symlink()] if p.exists() else []
def rel(p):
 try:return str(p.relative_to(R))
 except ValueError:return str(p).replace(str(pathlib.Path.home()),'~',1)
def paths(x):
 if isinstance(x,dict):
  if x.get('status') in ['done','rejected','abandoned','discarded','failed']:return
  for v in x.values():yield from paths(v)
 elif isinstance(x,list):
  for v in x:yield from paths(v)
 elif isinstance(x,str):
  yield from re.findall(r'(?:outputs|models|\.venv[-\w]*)/[^\s`"\),;]+',x)
active={p:'BEST explicit' for p in ['models/v7-b-asr2-8bit-01','models/v7-b-asr2-fp16-01','models/qwen3.5-4b-4bit','models/hf-qwen3.5-4b','models/hf-qwen3-asr-original','outputs/e5-fewshot-bank-v4-02','outputs/e5-training-bundle-v4-01','outputs/release/pipeline-01']}
for f in ['outputs/BEST.json','research/lifemate/BEST.json','outputs/handoff/candidates.json','outputs/handoff/pipeline-requests.json','outputs/handoff/public-requests.json','outputs/handoff/kaggle-claims.json','outputs/handoff/mac-model.json']:
 p=R/f
 if p.exists():
  for a in paths(json.loads(p.read_text())):
   if (R/a).exists():active[a]=f
claims=json.load(open(R/'outputs/handoff/kaggle-claims.json'))['claims']
for c in claims:
 if c.get('status') not in ['done','rejected','abandoned','discarded','failed'] and c.get('job'):
  p='outputs/kaggle/'+c['job']
  if (R/p).exists():active[p]='open claim '+c['status']
(D/'active.txt').write_text('\n'.join(sorted(active))+'\n');save('active-reasons.json',active)
save('active-files-before.json',{rel(f):[f.stat().st_size,f.stat().st_mtime_ns] for a in active for f in files(R/a)})
wt=[l[9:] for l in run(['git','worktree','list','--porcelain']).stdout.splitlines() if l.startswith('worktree ')]
save('git-worktrees-before.json',{rel(pathlib.Path(w)):{'head':run(['git','-C',w,'rev-parse','HEAD']).stdout.strip(),'status':run(['git','-C',w,'status','--porcelain=v1','-uall']).stdout} for w in wt})
tracked=run(['git','ls-files','-z']).stdout.split('\0');save('tracked-hashes-before.json',{p:sha(R/p) for p in tracked if p and (R/p).is_file()})
small={}
for root,dirs,fs in os.walk(R/'outputs',followlinks=False):
 dirs[:]=[d for d in dirs if pathlib.Path(root,d)!=D and d not in ['.git','__pycache__']]
 for n in fs:
  p=pathlib.Path(root,n)
  if p.is_symlink():continue
  if p.suffix in ['.json','.jsonl','.md','.log','.csv','.txt','.py','.ipynb'] and p.stat().st_size<50*1024*1024:small[rel(p)]=sha(p)
save('small-output-hashes-before.json',small)
best={rel(p):sha(p) for d in ['v7-b-asr2-fp16-01','v7-b-asr2-8bit-01'] for p in files(R/'models'/d) if p.suffix=='.safetensors'};save('best-hashes-before.json',best)
assert list(best.values())==['301ea95a2011dbf68e61e7cb5d41502c22294a279cd2eb3577a60ee94ca555bf','cca4c980e5b8a8e2c6e6698c357a024fcf3fd0d30f0e666deb9ac7ece485d69c']
roots=[]
for p in ['outputs/deployment-c1l3-v4-01','outputs/deployment-c1l3e5-v4-01','outputs/kaggle/deploy-c1l3e5-v4-01/dataset/package','outputs/release/v7-c-fixedfp16-smoke-package-01','outputs/release/v7-c-exactcache-smoke-package-01']:roots.append(('B',R/p))
for job in (R/'outputs/kaggle').iterdir():
 if not job.is_dir():continue
 for pat in ['payload','dataset/bundle.tar.gz','dataset/package','upload/*.tar.gz','results/**/checkpoint-*','results/**/merged-asr/model.safetensors']:
  for p in job.glob(pat):
   if p.exists() and not any(p==a[1] for a in roots):roots.append(('C',p))
for p in (R/'models').iterdir():
 if p.is_dir() and rel(p) not in active:roots.append(('E',p))
for p in ['outputs/model-research/PhoWhisper-medium','outputs/model-research/whisper-large-v3-turbo']:roots.append(('E',R/p))
for p in (R/'outputs').glob('*convert*/original-format'):roots.append(('E',p))
heavy=['.safetensors','.bin','.pt','.pth','.gguf','.npz','.tar','.gz','.zip']
inv=[]
for group,p in roots:
 fs=files(p);hs=[f for f in fs if f.suffix in heavy]
 if not hs:continue
 protected=[a for a in active if p==R/a or R/a in p.parents or p in (R/a).parents]
 recent=max([f.stat().st_mtime for f in fs],default=0)>time.time()-7200
 inv.append({'group':group,'path':rel(p),'bytes':sum(f.stat().st_size for f in hs),'files':[rel(f) for f in hs],'active':protected,'recent2h':recent})
save('inventory.json',inv)
print('baseline',len(small),'small outputs;',len(active),'active paths; BEST hashes PASS')
for a in inv:
 if a['bytes']>100*1024*1024:print(a['group'],round(a['bytes']/2**30,3),a['path'],'ACTIVE' if a['active'] else '', 'RECENT' if a['recent2h'] else '')

import os,json,hashlib,subprocess,pathlib,re,datetime
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08'
def digest(p,alg='sha256'):
 h=hashlib.new(alg)
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def run(args):return subprocess.check_output(args,text=True)
def save(n,v):(O/n).write_text(json.dumps(v,indent=2)+'\n')
git={}
for checkout in [x[9:] for x in run(['git','worktree','list','--porcelain']).splitlines() if x.startswith('worktree ')]:
 files={}
 for n in filter(None,run(['git','-C',checkout,'ls-files','-co','--exclude-standard','-z']).split('\0')):
  p=pathlib.Path(checkout)/n
  if p.is_symlink():files[n]={'symlink':os.readlink(p)}
  elif p.is_file():files[n]={'sha256':digest(p),'bytes':p.stat().st_size}
 git[checkout]={'head':run(['git','-C',checkout,'rev-parse','HEAD']).strip(),'status':run(['git','-C',checkout,'status','--porcelain=v1','-uall']),'files':files}
save('git-before.json',git)
active=set(['.venv','.venv-full','outputs/handoff/v16/api-venv','outputs/release/pipeline-03','models/hf-qwen3.5-4b','models/hf-qwen3-asr-original','models/v7-b-asr2-8bit-01','models/v7-b-asr2-fp16-01','models/v10-d-main-4bit','models/v10-d-main-download','outputs/e5-fewshot-bank-v4-02','outputs/e5-training-bundle-v4-01','outputs/submissions','outputs/handoff/v16','outputs/handoff/v17','outputs/BEST.json','research/lifemate/BEST.json'])
sources={};pattern=r'(?:models|outputs|research|scripts|kaggle|configs|\.worktrees)/[A-Za-z0-9_./+@=:-]+'
closed={'done','rejected','abandoned','discarded','failed','closed'}
def extract(v,src):
 for m in re.findall(pattern,json.dumps(v)):
  m=m.rstrip('.:')
  if (R/m).exists() or (R/m).is_symlink():
   if m in ['outputs','outputs/handoff','outputs/kaggle','outputs/release','models','scripts','research','kaggle','.worktrees']:continue
   active.add(m);sources.setdefault(m,[]).append(src)
def walk(v,src):
 if isinstance(v,dict):
  if 'status' in v:
   if str(v['status']).lower() not in closed:extract(v,src)
   return
  for k,x in v.items():walk(x,src+':'+k)
 elif isinstance(v,list):
  for i,x in enumerate(v):walk(x,src+':'+str(i))
for p in sorted((R/'outputs/handoff').glob('*.json')):
 if p.name in ['disk-cleanup.json','disk-requests.json','accounts.json','mac-model.json']:continue
 try:walk(json.loads(p.read_text()),str(p.relative_to(R)))
 except (ValueError,OSError):pass
for n in ['research/lifemate/V16-NOW.md','research/lifemate/V17-NOW.md','outputs/handoff/v16/BOARD.md','outputs/handoff/v17/BOARD.md','research/lifemate/codex-v17.md']:
 p=R/n
 if p.exists():extract(p.read_text(),n)
# Protect both running claims and all acc5 / acc7 locally identified jobs without querying either account.
claims=json.loads((R/'outputs/handoff/kaggle-claims.json').read_text())['claims']
for c in claims:
 if c.get('status') in ['running','queued','claimed'] or c.get('account') in ['acc5','acc7']:
  p='outputs/kaggle/'+c.get('job','');
  if (R/p).exists():active.add(p)
for p in (R/'outputs/kaggle').glob('v16-b*'):active.add(str(p.relative_to(R)))
for p in (R/'outputs').glob('*b3*'):active.add(str(p.relative_to(R)))
for p in (R/'outputs/handoff').glob('v16/*b3*'):active.add(str(p.relative_to(R)))
# Explicit code tools; dirty and tracked source are protected separately in git-before.json.
for n in ['outputs/handoff/v15/collect_b_reports.py','scripts/v15_panel.py','scripts/make_submission.py','scripts/validate_submission.py','scripts/build_public_jobs.py']:
 if (R/n).exists():active.add(n)
active=sorted(n for n in active if (R/n).exists() or (R/n).is_symlink())
(O/'active.txt').write_text('\n'.join(active)+'\n');save('active-sources.json',sources)
files={}
for n in active:
 p=R/n
 seq=[p] if p.is_file() or p.is_symlink() else (pathlib.Path(d)/f for d,ds,fs in os.walk(p,followlinks=False) for f in fs)
 for f in seq:
  if f.is_symlink():files[str(f.relative_to(R))]={'symlink':os.readlink(f)}
  elif f.is_file():s=f.stat();files[str(f.relative_to(R))]={'bytes':s.st_size,'mtime_ns':s.st_mtime_ns}
save('active-before.json',files)
weights={}
for n in ['models/v7-b-asr2-8bit-01','models/v7-b-asr2-fp16-01','models/v10-d-main-4bit','models/v10-d-main-download','models/hf-qwen3.5-4b','models/hf-qwen3-asr-original']:
 for p in (R/n).rglob('*.safetensors'):
  if p.is_file():weights[str(p.relative_to(R))]=digest(p)
save('best-hashes-before.json',weights)
tar=R/'outputs/release/pipeline-03/lifemate-pipeline03-v16-cleanup.tar';s=tar.stat()
receipt={'path':str(tar.relative_to(R)),'bytes':s.st_size,'mtime_ns':s.st_mtime_ns,'md5':digest(tar,'md5')}
assert receipt['bytes']==13731736576 and receipt['md5']=='eb5b48adc6dee6e68baa821c4ddecfbd',receipt
save('tar-before.json',receipt)
print('Baseline complete',len(git),'checkouts,',len(files),'active files,',len(weights),'BEST weight hashes, tar MD5 PASS',flush=True)

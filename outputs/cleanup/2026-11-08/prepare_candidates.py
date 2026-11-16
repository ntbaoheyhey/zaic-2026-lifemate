import pathlib,json,os,hashlib,collections,subprocess,time,concurrent.futures
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08';active=(O/'active.txt').read_text().splitlines();claim=json.loads((R/'outputs/handoff/kaggle-claims.json').read_text())['claims']
refs=json.loads((R/'outputs/cleanup/2026-11-07/remote-job-refs.json').read_text());byjob={x['job']:x for x in refs}
for c in claim:
 if c.get('kernel_slug') and '/' in c['kernel_slug']:byjob[c['job']]={'job':c['job'],'slug':c['kernel_slug'],'account':c['account']}
owners={x['slug'].split('/')[0]:x['account'] for x in byjob.values() if '/' in x['slug']}
for p in (R/'outputs/kaggle').glob('*/kernel/kernel-metadata.json'):
 d=json.loads(p.read_text());ref=d.get('id','');job=p.parent.parent.name
 if '/' in ref and ref.split('/')[0] in owners:byjob[job]={'job':job,'slug':ref,'account':owners[ref.split('/')[0]]}
for j,x in byjob.items():
 if x['account'] in ['acc5','acc7'] and (R/'outputs/kaggle'/j).exists():active.append('outputs/kaggle/'+j)
# Existing registered recovery chain sources remain preserved until exact duplicates are proven.
protected_deps=set(json.loads((R/'outputs/cleanup/2026-11-07/deep-01/archive-restore-dependencies.json').read_text()))
def protected(n):return any(n==a or n.startswith(a+'/') for a in active) or '/t053' in n.lower()
# Only non-provenance binary payloads are candidates; actual competition kit is only read.
audio=[]
for p in (R/'outputs/kaggle').rglob('*.wav'):
 n=str(p.relative_to(R))
 if p.is_symlink() or protected(n):continue
 if time.time()-p.stat().st_mtime<7200:continue
 audio.append(p)
# Identify independent retained original audio by basename and exact SHA-256.
originals=collections.defaultdict(list)
for p in (pathlib.Path.home()/'Downloads/train+public_test').rglob('*.wav'):
 if p.is_file():originals[(p.name,p.stat().st_size)].append(p)
cache={};verified=[];unmatched=[]
def digest(p):
 k=str(p)
 if k not in cache:
  h=hashlib.sha256()
  with p.open('rb') as f:
   for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
  cache[k]=h.hexdigest()
 return cache[k]
for i,p in enumerate(audio):
 s=p.stat();cands=originals[(p.name,s.st_size)];h=digest(p)
 source=next((q for q in cands if digest(q)==h),None)
 row={'path':str(p.relative_to(R)),'bytes':s.st_size,'sha256':h,'mtime_ns':s.st_mtime_ns,'restore_dependency':str(p.relative_to(R)) in protected_deps}
 if source:row['source']=str(source);verified.append(row)
 else:unmatched.append(row)
(O/'audio-duplicates.json').write_text(json.dumps(verified,indent=2)+'\n');(O/'audio-unmatched.json').write_text(json.dumps(unmatched,indent=2)+'\n');(O/'job-refs.json').write_text(json.dumps(byjob,indent=2)+'\n');(O/'protected-account-paths.txt').write_text('\n'.join(sorted(set(active)))+'\n')
groups=collections.Counter()
for x in verified:groups[x['path'].split('/')[2]]+=x['bytes']
print('Exact audio copies:',len(verified),sum(x['bytes'] for x in verified)/1e9,'GB; unmatched',len(unmatched))
print('By job',[(k,round(v/1e6)) for k,v in groups.most_common()])

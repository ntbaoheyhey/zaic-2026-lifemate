import pathlib,os,json,gzip,tarfile,hashlib,base64,zlib,collections,struct,time
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08'; inv=json.loads((O/'new-archive-inventory.json').read_text()); cache={};index=collections.defaultdict(list)
for d,dirs,files in os.walk(R,followlinks=False):
 dirs[:]=[x for x in dirs if x not in ['.git','.worktrees','__pycache__'] and not x.startswith('.venv') and not pathlib.Path(d,x).is_symlink()]
 if 'outputs/cleanup' in d:dirs[:]=[];continue
 for n in files:
  p=pathlib.Path(d)/n
  if not p.is_symlink() and p.is_file():index[(n,p.stat().st_size)].append(p)
for p in (pathlib.Path.home()/'Downloads/train+public_test').rglob('*.wav'):
 if p.is_file():index[(p.name,p.stat().st_size)].append(p)
def digest(p):
 s=p.stat();key=(str(p),s.st_size,s.st_mtime_ns)
 if key not in cache:
  h=hashlib.sha256()
  with p.open('rb') as f:
   for b in iter(lambda:f.read(2**20),b''):h.update(b)
  cache[key]=h.hexdigest()
 return cache[key]
def gzheader(p):
 with p.open('rb') as f:
  h=f.read(10);flags=h[3]
  if flags&4:
   b=f.read(2);h+=b+f.read(int.from_bytes(b,'little'))
  for flag in [8,16]:
   if flags&flag:
    while True:
     b=f.read(1);h+=b
     if b==b'\0':break
  if flags&2:h+=f.read(2)
  return h
def read_tail(p):
 with p.open('rb') as f:
  f.seek(-8,2);return f.read(8)
results=[]
for x in inv:
 if not x['path'].endswith('.tar.gz'):continue
 if (R/x['path']).open('rb').read(10)[8]!=0:continue
 p=R/x['path'];start=time.time();job=R/pathlib.Path(x['path']).parents[1];result={'path':x['path'],'bytes':x['bytes'],'sha256':x['sha256'],'missing':[],'sources':[]}
 try:
  with tarfile.open(p) as t:members=[m for m in t.getmembers() if m.isfile()]
  spec={'archive':x['path'],'expected_sha256':x['sha256'],'parts':[],'gzip_header':base64.b64encode(gzheader(p)).decode(),'gzip_trailer':base64.b64encode(read_tail(p)).decode(),'level':3}
  ch=hashlib.sha256();ch.update(base64.b64decode(spec['gzip_header']));comp=zlib.compressobj(3,zlib.DEFLATED,-15)
  with gzip.open(p,'rb') as f:
   pos=0
   for m in members:
    literal=f.read(m.offset_data-pos);pos+=len(literal);ch.update(comp.compress(literal));spec['parts'].append({'literal':base64.b64encode(literal).decode()})
    h=hashlib.sha256();remaining=m.size
    while remaining:
     b=f.read(min(2**20,remaining));remaining-=len(b);pos+=len(b);h.update(b);ch.update(comp.compress(b))
    hs=h.hexdigest();paths=[p.parent/m.name,job/m.name,job/'portable'/m.name,job/'dataset'/m.name,job/'payload'/m.name]
    paths += index.get((pathlib.Path(m.name).name,m.size),[])
    source=next((q for q in dict.fromkeys(paths) if q.is_file() and not q.is_symlink() and q.stat().st_size==m.size and digest(q)==hs),None)
    if source is None:result['missing'].append({'member':m.name,'bytes':m.size,'sha256':hs})
    else:
     src=str(source.relative_to(R)) if source.is_relative_to(R) else str(source);result['sources'].append(src);spec['parts'].append({'path':src,'bytes':m.size,'sha256':hs})
   literal=f.read();ch.update(comp.compress(literal));spec['parts'].append({'literal':base64.b64encode(literal).decode()})
  ch.update(comp.flush());ch.update(base64.b64decode(spec['gzip_trailer']));result['recompression_sha256']=ch.hexdigest();result['exact_recompression']=ch.hexdigest()==x['sha256'];result['fully_restorable']=not result['missing'] and result['exact_recompression']
  if result['fully_restorable']:
   dest=O/'archive-restores';dest.mkdir(exist_ok=True);q=dest/(hashlib.sha256(x['path'].encode()).hexdigest()[:20]+'.json.gz')
   with gzip.open(q,'wt') as f:json.dump(spec,f,separators=(',',':'))
   result['restore_spec']=str(q.relative_to(R))
 except Exception as e:result['error']=type(e).__name__+': '+str(e)
 result['elapsed_seconds']=round(time.time()-start,2);results.append(result);(O/'archive-proof-level3.json').write_text(json.dumps(results,indent=2));print(x['path'],'restorable',result.get('fully_restorable'),'missing',len(result['missing']),'time',result['elapsed_seconds'],flush=True)

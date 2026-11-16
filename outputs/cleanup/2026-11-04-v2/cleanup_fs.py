import os,json,pathlib,subprocess,hashlib,time,datetime,shlex
R=pathlib.Path.cwd();D=R/'outputs/cleanup/2026-11-04-v2'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def now():return datetime.datetime.now().astimezone().isoformat()
def q(s):return shlex.quote(str(s))
def rel(p):return str(p.relative_to(R))
active=[R/p for p in (D/'active.txt').read_text().splitlines()];tracked=set(subprocess.check_output(['git','ls-files','-z'],text=True).split('\0'))
def record(t):
 dst=R/(t['path']+'.DELETED.json');dst.write_text(json.dumps(t,ensure_ascii=False,indent=2)+'\n')
 with (D/'tombstones.jsonl').open('a') as f:f.write(json.dumps(t,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
def skip(path,why):
 with (D/'kept.jsonl').open('a') as f:f.write(json.dumps({'path':path,'reason':why})+'\n')
 print('KEEP',path,why,flush=True)
def check(p,exception=False):
 if not exception and any(p==a or a in p.parents or p in a.parents for a in active):return 'active'
 fs=[p] if p.is_file() else [f for f in p.rglob('*') if f.is_file() and not f.is_symlink()]
 if any(f.stat().st_mtime>time.time()-7200 for f in fs if not f.name.endswith(".DELETED.json")):return 'modified within 2h'
 if any(rel(f) in tracked for f in fs):return 'tracked files in candidate'
 cmd=['lsof','-nP','+D',str(p)] if p.is_dir() else ['lsof','-nP',str(p)]
 z=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
 with (D/'lsof-candidates.jsonl').open('a') as f:f.write(json.dumps({'path':rel(p),'rc':z.returncode,'stdout':z.stdout,'stderr':z.stderr})+'\n')
 if z.stdout.strip() or z.returncode not in [0,1]:return 'open by process or lsof failure'
 return None
def delete_file(p,group,restore,reason):
 assert p.is_file() and not p.is_symlink() and rel(p) not in tracked
 st=p.stat();h=sha(p);t={'path':rel(p),'bytes':st.st_size,'allocated_bytes':st.st_blocks*512,'sha256':h,'deleted_at':now(),'reason':reason,'restore':restore+'; required sha256 '+h,'group':group};record(t)
 assert (p.stat().st_size,p.stat().st_mtime_ns)==(st.st_size,st.st_mtime_ns)
 z=subprocess.run(['rm','--',str(p)],capture_output=True,text=True);assert z.returncode==0,z.stderr
 with (D/'actions.tsv').open('a') as f:f.write(f'{now()}\t{group}\trm\t{rel(p)}\t{st.st_size}\t0\n')
 return st.st_size
remote={x['job']:x for x in json.load(open(D/'remote-audit.json'))};inv=json.load(open(D/'inventory.json'))
# Retained source weights are validated, so duplicate restoration uses exact bytes.
sources={}
for name in ['models/hf-qwen3.5-4b','models/hf-qwen3-asr-original','models/v7-b-asr2-fp16-01','models/v7-b-asr2-8bit-01','models/p2-asr-ft-396-fp16-v5-02']:
 for p in (R/name).glob('*.safetensors'):sources[sha(p)]=rel(p)
(D/'retained-source-hashes.json').write_text(json.dumps(sources,indent=2))
def restore(p,group):
 h=sha(p)
 if h in sources and sources[h]!=rel(p):return 'mkdir -p '+q(rel(p.parent))+' && cp '+q(sources[h])+' '+q(rel(p))
 # Find provenance manifest for the closest model directory.
 for parent in [p.parent,*p.parents]:
  if parent==R:break
  m=parent/'download-manifest.json'
  if m.exists():
   x=json.loads(m.read_text());repo=x.get('repo_id');rev=x.get('revision');conv=x.get('conversion')
   if repo and rev and not conv:return f'hf download {q(repo)} --revision {q(rev)} --local-dir {q(rel(parent))}'
   if repo=='Qwen/Qwen3-ASR-0.6B' and isinstance(conv,str):return f'hf download {repo} --revision {rev} --local-dir models/hf-qwen3-asr-original && .venv/bin/python scripts/prepare_asr_hf.py --source models/hf-qwen3-asr-original --output {q(rel(parent))}; use converter_sha256 {x.get("converter_sha256")} recorded in retained download-manifest.json'
   if rel(p).startswith('models/qwen3-asr-0.6b-bf16-v5-01/'):
    return '.venv/bin/python scripts/convert_asr_mlx.py --source models/hf-qwen3-asr-original --output models/qwen3-asr-0.6b-bf16-v5-01 --run-dir outputs/restore-asr-bf16'
   break
 if rel(p).startswith('models/v7-b-llm-fast-'):
  r=remote.get('v6-ft-fast-epoch-01',{});listing=D/'remote-v6-ft-fast-epoch-01-inventory.txt'
  if r.get('status')=='COMPLETE' and listing.exists() and 'adapter_model.safetensors' in listing.read_text():
   return f'KAGGLE_CONFIG_DIR=~/.kaggle-acc2 kaggle kernels output {r["slug"]}; use lora-epoch/checkpoint-000131 and retained download-manifest.json conversion recipe to rebuild this model; pinned adapter sha256 a57464e4d87591abf5d75474b0de95dda45599f1da4a9ecf66b9f0fac590b921'
 return None
if __name__=='__main__':
 total=0
 for item in inv:
  if item['group'] not in ['B','E']:continue
  p=R/item['path'];why=check(p)
  if why:skip(item['path'],why);continue
  count=0
  for name in item['files']:
   f=R/name;res=restore(f,item['group'])
   if not res:skip(name,'needs Drive or verified exact restore source');continue
   count+=delete_file(f,item['group'],res,'Superseded package/model; active set excluded; source provenance retained')
  total+=count;print('DELETED',item['group'],item['path'],round(count/2**30,3),flush=True)
 print('DONE GiB',total/2**30,flush=True)

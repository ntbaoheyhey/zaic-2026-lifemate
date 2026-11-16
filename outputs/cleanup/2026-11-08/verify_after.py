import pathlib,json,hashlib,subprocess,os,datetime
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08'
def save(n,v):(O/n).write_text(json.dumps(v,indent=2)+'\n')
def digest(p,alg='sha256'):
 h=hashlib.new(alg)
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def run(args):return subprocess.check_output(args,text=True)
old=json.loads((O/'git-before.json').read_text());git={}
for root in old:
 files={}
 for n in filter(None,run(['git','-C',root,'ls-files','-co','--exclude-standard','-z']).split('\0')):
  p=pathlib.Path(root)/n
  if p.is_symlink():files[n]={'symlink':os.readlink(p)}
  elif p.is_file():files[n]={'sha256':digest(p),'bytes':p.stat().st_size}
 git[root]={'head':run(['git','-C',root,'rev-parse','HEAD']).strip(),'status':run(['git','-C',root,'status','--porcelain=v1','-uall']),'files':files}
save('git-after.json',git);diff=[]
for root in old:
 for key in ['head','status']:
  if old[root][key]!=git[root][key]:diff.append({'root':root,'field':key})
 for n in set(old[root]['files'])|set(git[root]['files']):
  if old[root]['files'].get(n)!=git[root]['files'].get(n):diff.append({'root':root,'path':n})
weights={n:digest(R/n) for n in json.loads((O/'best-hashes-before.json').read_text())};save('best-hashes-after.json',weights)
tar=json.loads((O/'tar-before.json').read_text());p=R/tar['path'];s=p.stat();newtar={'path':tar['path'],'bytes':s.st_size,'mtime_ns':s.st_mtime_ns,'md5':digest(p,'md5')};save('tar-after.json',newtar)
active=json.loads((O/'active-before.json').read_text());errors=[]
for n,x in active.items():
 p=R/n
 if 'symlink' in x:
  if not p.is_symlink() or os.readlink(p)!=x['symlink']:errors.append(n)
 elif not p.is_file() or p.stat().st_size!=x['bytes']:errors.append(n)
missing=[n for n in (O/'active.txt').read_text().splitlines() if not (R/n).exists() and not (R/n).is_symlink()]
protected=['lifemate:pipeline-03-v16-cleanup','lifemate:pipeline-03-main-mmr','lifemate-runtime:v7-c-py313-02'];docker=json.loads(run(['docker','image','inspect']+protected));save('docker-inspect-after.json',docker);before=json.loads((O/'docker-inspect-before.json').read_text());docker_ok=all(next(x for x in before if x['Id']==d['Id'])==d for d in docker)
raw=subprocess.check_output(['curl','--silent','--show-error','--unix-socket',str(pathlib.Path.home()/'.docker/run/docker.sock'),'http://localhost/system/df'],text=True);(O/'docker-system-after.json').write_text(raw);after=json.loads(raw);b=json.loads((O/'docker-system-before.json').read_text());cache_same={x['ID']:x['Size'] for x in b['BuildCache']}=={x['ID']:x['Size'] for x in after['BuildCache']};vol_same=b.get('Volumes')==after.get('Volumes')
nonproject=lambda d:{x['Id']:x for x in d['Images'] if not any('lifemate' in s or 'zaic' in s for s in (x.get('RepoTags') or []))};unrelated_same=nonproject(b)==nonproject(after)
cli=subprocess.run([str(pathlib.Path.home()/'.kaggle-venv/bin/kaggle'),'--version'],capture_output=True,text=True);(O/'kaggle-cli-after.txt').write_text(cli.stdout+cli.stderr)
receipts=[json.loads(s) for s in (O/'tombstones.jsonl').read_text().splitlines()];receipt_errors=[]
for x in receipts:
 if x['path'].startswith('docker-'):continue
 for f in x.get('files',[]):
  if (R/f['path']).exists():receipt_errors.append(f['path'])
result={'git_exact_match':not diff,'git_differences':diff,'best_hashes_match':weights==json.loads((O/'best-hashes-before.json').read_text()),'tar_matches':newtar==tar,'active_files_checked':len(active),'active_file_errors':errors,'missing_active_paths':missing,'protected_docker_images_match':docker_ok,'unrelated_docker_images_match':unrelated_same,'docker_build_cache_unchanged':cache_same,'docker_volumes_unchanged':vol_same,'kaggle_cli_exit':cli.returncode,'tombstone_errors':receipt_errors}
result['passed']=not diff and result['best_hashes_match'] and result['tar_matches'] and not errors and not missing and docker_ok and unrelated_same and cache_same and vol_same and cli.returncode==0 and not receipt_errors
save('integrity-after.json',result);print(json.dumps(result,indent=2));raise SystemExit(0 if result['passed'] else 1)

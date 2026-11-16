import pathlib,json,subprocess,os,hashlib,collections,time
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08'
def save(n,v):(O/n).write_text(json.dumps(v,indent=2)+'\n')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
# External whole-machine inventory ownership: no path-name-only external deletion.
repos=json.loads((O/'repository-ownership.json').read_text());project=[x['path'] for x in repos if x['project']]
save('project-repositories.json',project)
print('Project repos',project,flush=True)
# Keep currently documented base tokenizer files; inspect calls before deleting only reloadable base weights.
for rel in ['models/qwen3.5-4b-4bit','outputs/v13-eng/t018-setup-01/environments/main','outputs/v13-eng/t018-setup-01/environments/torch']:
 p=R/rel;files=[x for x in p.rglob('*') if x.is_file() and not x.is_symlink()]
 z=subprocess.run(['lsof','+D',str(p)],capture_output=True,text=True,timeout=90)
 row={'path':rel,'bytes':sum(x.stat().st_size for x in files),'newest_mtime':max(x.stat().st_mtime for x in files),'recent_2h':[str(x.relative_to(R)) for x in files if time.time()-x.stat().st_mtime<7200],'lsof_exit':z.returncode,'lsof_stdout':z.stdout,'lsof_stderr':z.stderr}
 save('directory-check-'+p.name+'.json',row);print(rel,'recent',len(row['recent_2h']),'lsof',z.returncode,flush=True)
# Save exact dependency lists of retired replica environments before any partial cleanup.
for label in ['main','torch']:
 p=R/'outputs/v13-eng/t018-setup-01/environments'/label
 z=subprocess.run([str(p/'bin/python'),'-m','pip','freeze','--all'],capture_output=True,text=True,timeout=40,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
 (O/('environment-'+label+'-requirements.txt')).write_text(z.stdout);save('environment-'+label+'-freeze.json',{'exit':z.returncode,'stderr':z.stderr})
# Drive-eligible unique experiment arrays, retained previous investigation.
unique=[]
for rel in ['outputs/v11-r7-l16-t32-blanket-01/gradients.npz','outputs/v11-r1-tool-filter-cpu-01/classifier.npz','outputs/v11-r7-l16-t32-frozen-prefix-02/gradients.npz']:
 p=R/rel;s=p.stat();unique.append({'path':rel,'bytes':s.st_size,'mtime_ns':s.st_mtime_ns,'sha256':sha(p)})
save('unique-backup-manifest.json',unique)
print('Unique backup files',len(unique),sum(x['bytes'] for x in unique),flush=True)

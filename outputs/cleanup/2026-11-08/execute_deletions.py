import pathlib,json,os,time,datetime,subprocess,csv,hashlib,shlex
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08'
assert json.loads((O/'preflight-delete.json').read_text())['passed']
assert json.loads((R/'outputs/handoff/disk-cleanup.json').read_text())['by']=='cleanup-v4'
assert not (R/'outputs/handoff/mac-model.lockdir').exists()
plan=json.loads((O/'delete-plan.json').read_text());active=(O/'active.txt').read_text().splitlines();now=lambda:datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).isoformat()
def free():return os.statvfs('/System/Volumes/Data').f_bavail*os.statvfs('/System/Volumes/Data').f_frsize
# Complete reviewable TSV, including protected heavy provenance and machine-wide candidates.
cols=['path','bytes','group','what','decision','reason','evidence','restore']
with (O/'plan.tsv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=cols,delimiter='\t');w.writeheader()
 for a in plan:w.writerow({'path':a['path'],'bytes':a['bytes'],'group':a['group'],'what':a['kind'],'decision':'XOÁ_MỘT_PHẦN' if len(a['files'])>1 else 'XOÁ','reason':a['reason'],'evidence':json.dumps(a['evidence'],ensure_ascii=False),'restore':a['restore']})
 planned={x['path'] for a in plan for x in a['files']}
 for x in json.loads((O/'repo-heavy-hashes.json').read_text()):
  if x['path'] in planned:continue
  p=x['path'];reason='Protected provenance / current dependency, or uncollected/uncertain restoration; detailed follow-up in user-decisions.tsv.'
  if any(p==a or p.startswith(a+'/') for a in active):reason='Active BEST/release, required environment, selected adapter, open handoff or excluded account.'
  elif pathlib.Path(p).suffix in ['.json','.jsonl','.txt','.md','.log','.csv','.tsv','.py','.ipynb']:reason='Provenance/data record explicitly preserved regardless of size.'
  w.writerow({'path':p,'bytes':x['bytes'],'group':'A' if p.startswith('outputs/release/') else 'B' if p.startswith('outputs/kaggle/') else 'C' if p.startswith('models/') else 'K','what':'Heavy file','decision':'GIỮ','reason':reason,'evidence':json.dumps(x),'restore':''})
 for x in json.loads((O/'kaggle-directories.json').read_text()):
  if x['path'] in [a['path'] for a in plan]:continue
  w.writerow({'path':x['path'],'bytes':x['bytes'],'group':'B','what':'Kaggle job directory','decision':'GIỮ','reason':'Protected provenance, active/excluded account, missing terminal results or no verified recoverable binary outside protection.','evidence':json.dumps(x),'restore':''})
 d=json.loads((O/'docker-delete-plan.json').read_text());w.writerow({'path':d['path'],'bytes':d['bytes'],'group':'I','what':d['kind'],'decision':'XOÁ','reason':d['reason'],'evidence':json.dumps(d['evidence']),'restore':d['restore']})
 for x in json.loads((O/'machine-classification.json').read_text()):
  if x['classification']=='DỰ_ÁN':continue
  w.writerow({'path':x['path'],'bytes':x['bytes'],'group':'K','what':'Machine area; overlapping allocated size','decision':'GIỮ','reason':'Outside authorized deletion scope; measured only.','evidence':json.dumps(x,ensure_ascii=False),'restore':''})
# Deletion receipts are durable before unlinking any payload. Caches/environment files need no per-file SHA.
actions=(O/'actions.tsv').open('w');writer=csv.writer(actions,delimiter='\t');writer.writerow(['time','group','path','files','bytes','observed_df_delta','status']);actions.flush()
ledger=(O/'tombstones.jsonl').open('a');done=[]
for i,a in enumerate(plan):
 assert not (R/'outputs/handoff/mac-model.lockdir').exists(),'Mac model lock appeared; stop before next action'
 for x in a['files']:
  p=R/x['path'];s=p.lstat()
  assert p.is_file() and not p.is_symlink() and s.st_size==x['bytes'] and s.st_mtime_ns==x['mtime_ns'],x['path']
  assert time.time()-s.st_mtime>7200 and not any(x['path']==k or x['path'].startswith(k+'/') for k in active)
 rec=dict(a,deleted_at=now());ledger.write(json.dumps(rec,ensure_ascii=False)+'\n');ledger.flush();os.fsync(ledger.fileno())
 if a['kind'] not in ['cache','environment-binaries']:
  side=R/(a['path']+'.DELETED.json');side.write_text(json.dumps(rec,indent=2)+'\n')
  # Sidecars must stay in ignored locations to preserve exact Git status.
  assert subprocess.run(['git','check-ignore','-q',str(side)],capture_output=True).returncode==0,str(side)
 before=free()
 for x in a['files']:(R/x['path']).unlink()
 after=free();writer.writerow([now(),a['group'],a['path'],len(a['files']),a['bytes'],after-before,'deleted']);actions.flush();done.append({'path':a['path'],'bytes':a['bytes'],'group':a['group'],'files':len(a['files'])})
 if i%100==0:print('Deleted groups',i+1,'/',len(plan),flush=True)
ledger.close();actions.close();(O/'local-actions-complete.json').write_text(json.dumps(done,indent=2)+'\n')
print('Local cleanup completed',len(done),'actions',sum(x['bytes'] for x in done),'bytes',flush=True)

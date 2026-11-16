"""Remove only the two closed ASR candidates with exact pinned recovery records."""
import hashlib,json,os,shutil,subprocess,time
from datetime import datetime,timedelta
from pathlib import Path
repo=Path.cwd();lock=Path('outputs/handoff/disk-cleanup.lockdir');lock.mkdir()
assert not Path('outputs/handoff/mac-model.lockdir').exists()
now=lambda:datetime.now().astimezone().isoformat()
Path('outputs/handoff/disk-cleanup.json').write_text(json.dumps({'by':'V21','started':now(),'expected_end':(datetime.now().astimezone()+timedelta(minutes=5)).isoformat(),'scope':'Closed PhoWhisper-medium and Whisper-turbo weights only'})+'\n')
sha=lambda p:hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
free_before=shutil.disk_usage(repo).free;items=[]
try:
 for folder in ['PhoWhisper-medium','whisper-large-v3-turbo']:
  directory=Path('outputs/model-research')/folder
  report=json.loads((Path('outputs/handoff/v20/asr-screen')/folder/'report.json').read_text())
  manifest=json.loads((directory/'download-manifest.json').read_text())
  for name in ['model.safetensors','pytorch_model.bin']:
   path=directory/name
   if not path.exists():continue
   assert not path.is_symlink() and path.stat().st_mtime<time.time()-7200
   assert not subprocess.check_output(['git','ls-files',str(path)])
   assert subprocess.run(['lsof','-F','n',str(path.resolve())],capture_output=True).returncode!=0
   digest=sha(path);assert digest==manifest['files_sha256'][name]
   tomb=path.with_name(path.name+'.DELETED.json');previous=json.loads(tomb.read_text())
   assert previous['sha256']==digest and previous.get('restore')
   entry={'path':str(path),'bytes':path.stat().st_size,'sha256':digest,'deleted_at':now(),'session':'V21','reason':'Closed v20 ASR screen; pinned recovery preserved; keep ASR2 and Zipformer noise source','restore':previous['restore'],'previous_tombstone':previous}
   tomb.write_text(json.dumps(entry,indent=2)+'\n');path.unlink();items.append({k:v for k,v in entry.items() if k!='previous_tombstone'})
   Path('outputs/cleanup/ledger.jsonl').open('a').write(json.dumps({'time':now(),'session':'V21','action':'remove-rejected-asr-weight','item':items[-1]})+'\n')
 report={'time':now(),'free_before_gib':free_before/2**30,'free_after_gib':shutil.disk_usage(repo).free/2**30,'removed_logical_gib':sum(r['bytes'] for r in items)/2**30,'items':items,'canonical_models_touched':False,'zipformer_retained':True,'solution1_touched':False}
 report['freed_gib']=report['free_after_gib']-report['free_before_gib']
 Path('work/v21/cleanup.json').write_text(json.dumps(report,indent=2)+'\n')
 Path('outputs/cleanup/ledger.jsonl').open('a').write(json.dumps({k:v for k,v in report.items() if k!='items'}|{'session':'V21','items':[r['path'] for r in items]})+'\n')
 print(json.dumps({k:v for k,v in report.items() if k!='items'}))
finally:lock.rmdir()

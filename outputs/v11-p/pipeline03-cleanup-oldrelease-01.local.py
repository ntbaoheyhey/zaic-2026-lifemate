import json,os,shutil,subprocess,time
from pathlib import Path
from datetime import datetime,timedelta
from autopilot_state import atomic_write,locked,now
from cuda_latency import digest
lock=Path('outputs/handoff/disk-cleanup.lockdir');lock.mkdir()
try:
 assert not Path('outputs/handoff/mac-model.lockdir').exists(),'R Mac lock active; do not clean'
 assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
 atomic_write('outputs/handoff/disk-cleanup.json',{'by':'P','started':now(),'expected_end':(datetime.fromisoformat(now())+timedelta(minutes=5)).isoformat(),'scope':'Superseded pipeline01 duplicate weights/image only; preserve all metadata and pipeline02 fallback/tar.'})
 pairs=[]
 for p in Path('outputs/release/pipeline-01/package/models').rglob('*.safetensors'):
  if p.stat().st_size<500*1024**2:continue
  role=p.parent.name;restore=Path('models/hf-qwen3.5-4b' if role=='llm' else 'models/v7-b-asr2-fp16-01')/p.name
  assert restore.is_file() and time.time()-p.stat().st_mtime>7200
  hashed=digest(p);assert hashed==digest(restore)
  pairs.append((p,restore,hashed,p.stat().st_size))
 check=subprocess.run(['lsof',*[str(x[0]) for x in pairs]],capture_output=True,text=True);assert check.returncode==1 and not check.stdout.strip(),'Old weights are open'
 before=shutil.disk_usage('.').free
 for p,source,hashed,size in pairs:
  tomb={'path':str(p),'bytes':size,'sha256':hashed,'deleted_at':now(),'session':'P','reason':'Superseded pipeline01; keep two release packages for current MMR and E5 fallback; exact local source verified before deletion.','restore':{'kind':'local-exact-copy','source':str(source),'sha256':hashed}}
  atomic_write(str(p)+'.DELETED.json',tomb);p.unlink()
 image=json.loads(Path('outputs/release/pipeline-01/image.json').read_text());oldid=image['image_id']
 ps=subprocess.run(['docker','ps','-aq','--filter','ancestor='+oldid],capture_output=True,text=True,check=True);assert not ps.stdout.strip()
 inspect=json.loads(subprocess.check_output(['docker','image','inspect',oldid],text=True));assert inspect[0]['Id']==oldid
 atomic_write('outputs/release/pipeline-01/docker-image.DELETED.json',{'time':now(),'image_id':oldid,'inspect':inspect,'reason':'Superseded by retained E5 and MMR; E5 image/tar retained.','restore':{'kind':'frozen-build-or-user-Drive-backup','build_context':'outputs/release/pipeline-01','weights_restore':'Each removed file has exact local-source SHA tombstone.','runtime_image_id':image['runtime_image_id'],'drive_receipt':'outputs/release/pipeline-01/drive.json'}})
 r=subprocess.run(['docker','image','rm','lifemate:pipeline-01-chua-qua-cong-timeout'],capture_output=True,text=True);assert r.returncode==0,r.stderr
 report={'time':now(),'session':'P','freed_gib':(shutil.disk_usage('.').free-before)/2**30,'df_after_gib':shutil.disk_usage('.').free/2**30,'items':[str(x[0]) for x in pairs]+[oldid],'logical_duplicate_bytes':sum(x[3] for x in pairs),'all_restore_sources_verified':True,'old_outputs_metadata_preserved':True}
 atomic_write('outputs/v11-p/pipeline03-cleanup-oldrelease-01.json',report)
 with locked('outputs/cleanup/ledger.jsonl'):
  h=Path('outputs/cleanup/ledger.jsonl').open('a');h.write(json.dumps(report)+'\n');h.close()
 print(json.dumps(report),flush=True)
finally:
 lock.rmdir()

"""Bounded private backup pieces; remote streamed SHA verification before deletion."""
import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path
from autopilot_state import atomic_write,locked,now
from cuda_latency import digest

base=Path('outputs/backup/pipeline02-drive-chunks-01')
source=Path('outputs/release/pipeline-02/pipeline-02-main-e5.tar')
planfile=base/'state.json'
parser=argparse.ArgumentParser();parser.add_argument('action',choices=['init','prepare','uploading','uploaded','verify']);parser.add_argument('--index',type=int)
a=parser.parse_args()
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
assert shutil.disk_usage('.').free>=120*2**30
if a.action=='init':
 assert not base.exists();base.mkdir(parents=True)
 known=json.loads(Path('outputs/v11-p/pipeline02-prebackup-hashes-01.json').read_text());st=source.stat()
 assert known['bytes']==st.st_size
 chunk=500*1024**2;count=(st.st_size+chunk-1)//chunk
 state={'time':now(),'source':str(source),'source_bytes':st.st_size,'source_mtime_ns':st.st_mtime_ns,'source_sha256':known['sha256'],'source_md5':known['md5'],'chunk_bytes':chunk,'chunks':count,'parent_folder_id':'1s485zMQ424ybd-H-ZcuSlai2c54AqNZ_','parent_private_verified':True,'verified_chunks':0,'verified_bytes':0,'status':'active','delete_original':False,'verification':'Each Drive part downloaded through authenticated connector file reference and streamed SHA256 checked against original slice; ordered complete byte coverage. Native DriveDesktop is absent; no eviction shortcut.'}
 atomic_write(planfile,state);print(json.dumps(state));sys.exit(0)
state=json.loads(planfile.read_text());st=source.stat()
assert st.st_size==state['source_bytes'] and st.st_mtime_ns==state['source_mtime_ns']
assert 0<=a.index<state['chunks']
name=f'pipeline-02-main-e5.tar.part{a.index:03d}.bin';part=base/name;receipt=base/f'part{a.index:03d}.json'
if a.action=='prepare':
 assert state['verified_chunks']==a.index and not receipt.exists() and not part.exists()
 assert not list(base.glob('*.bin'))
 assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
 offset=a.index*state['chunk_bytes'];size=min(state['chunk_bytes'],state['source_bytes']-offset)
 f=source.open('rb');f.seek(offset);g=part.open('xb');h=hashlib.sha256();remaining=size
 while remaining:
  block=f.read(min(8*1024**2,remaining));assert block
  g.write(block);h.update(block);remaining-=len(block)
 f.close();g.flush();os.fsync(g.fileno());g.close()
 record={'index':a.index,'name':name,'offset':offset,'bytes':size,'sha256':h.hexdigest(),'path':str(part),'prepared_at':now(),'status':'prepared'}
 atomic_write(receipt,record);print(json.dumps(record));sys.exit(0)
record=json.loads(receipt.read_text());assert record['index']==a.index
if a.action=='uploading':
 assert record['status']=='prepared' and part.stat().st_size==record['bytes']
 record.update(status='uploading',upload_started_at=now());atomic_write(receipt,record)
elif a.action=='uploaded':
 assert record['status']=='uploading';remote=json.load(sys.stdin)
 assert remote['success'] and remote['id'] and remote['parent_id']==state['parent_folder_id'] and remote['file_name']==name
 record.update(status='uploaded',remote=remote,uploaded_at=now());atomic_write(receipt,record)
elif a.action=='verify':
 assert record['status']=='uploaded';remote=json.load(sys.stdin)
 assert remote['id']==record['remote']['id'] and remote['bytes']==record['bytes'] and remote['shared'] is False
 assert remote['parent_ids']==[state['parent_folder_id']]
 h=hashlib.sha256();size=0
 with urllib.request.urlopen(remote['download_url'],timeout=90) as stream:
  while True:
   block=stream.read(8*1024**2)
   if not block:break
   size+=len(block);assert size<=record['bytes'];h.update(block)
 assert size==record['bytes'] and h.hexdigest()==record['sha256']
 assert part.stat().st_size==record['bytes'] and digest(part)==record['sha256']
 record.update(status='verified',verified_at=now(),remote_stream_bytes=size,remote_stream_sha256=h.hexdigest())
 atomic_write(receipt,record)
 atomic_write(str(part)+'.DELETED.json',{'time':now(),'path':str(part),'bytes':size,'sha256':record['sha256'],'reason':'Temporary backup chunk after authenticated remote readback hash match; originaltar still retained.','restore':{'kind':'Drive-private-part','file_id':record['remote']['id'],'sha256':record['sha256']}})
 part.unlink();record['local_temporary_deleted']=True;atomic_write(receipt,record)
 with locked(planfile):
  state=json.loads(planfile.read_text());assert state['verified_chunks']==a.index
  state.update(verified_chunks=a.index+1,verified_bytes=state['verified_bytes']+size,updated_at=now())
  if state['verified_chunks']==state['chunks']:
   assert state['verified_bytes']==state['source_bytes'];state['status']='all-parts-verified-manifest-pending'
  atomic_write(planfile,state)
print(json.dumps({k:v for k,v in record.items() if k!='remote'}))

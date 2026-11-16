"""Finish exact byte-verified backup before deleting the sole old Docker tar."""
import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path
from autopilot_state import atomic_write, locked, now

parser=argparse.ArgumentParser()
parser.add_argument('action', choices=['prepare-manifest','verify-manifest-and-retire'])
a=parser.parse_args()
base=Path('outputs/backup/pipeline02-drive-chunks-02')
statepath=base/'state.json'
state=json.loads(statepath.read_text())
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
assert shutil.disk_usage('.').free>=200*2**30
assert state['verified_chunks']==state['chunks']==137
assert state['verified_bytes']==state['source_bytes']
source=Path(state['source'])
assert source.stat().st_size==state['source_bytes'] and source.stat().st_mtime_ns==state['source_mtime_ns']
parts=[]
for i in range(state['chunks']):
 r=json.loads((base/f'part{i:03d}.json').read_text())
 assert r['status']=='verified' and r['local_temporary_deleted'] and r['index']==i
 assert r['remote_stream_bytes']==r['bytes'] and r['remote_stream_sha256']==r['sha256']
 assert r['offset']==i*state['chunk_bytes']
 assert r['remote']['parent_id']==state['parent_folder_id']
 assert r['remote']['file_name']==r['name']
 assert not Path(r['path']).exists()
 parts.append({k:r[k] for k in ['index','name','offset','bytes','sha256']}|{'drive_id':r['remote']['id']})
assert len({p['drive_id'] for p in parts})==137
assert sum(p['bytes'] for p in parts)==state['source_bytes']
assert parts[-1]['offset']+parts[-1]['bytes']==state['source_bytes']
manifest=base/'pipeline-02-main-e5.tar.manifest.json'
with source.open('rb') as f:
 original_sha=hashlib.file_digest(f,'sha256').hexdigest()
assert original_sha==state['source_sha256']

if a.action=='prepare-manifest':
 assert state['status']=='all-parts-verified-manifest-pending' and not manifest.exists()
 verification=json.loads(Path('outputs/release/pipeline-02/verification.json').read_text())
 result={'format':'lifemate-private-byte-backup-v1','time':now(),'original_name':source.name,
         'original_bytes':state['source_bytes'],'original_sha256':original_sha,
         'chunk_bytes':state['chunk_bytes'],'parts_folder_id':state['parent_folder_id'],
         'part_count':137,'parts':parts,'image_id':verification['image']['Id'],
         'restoration':'Download each listed Drive file in index order, verify each size/SHA256, concatenate raw bytes without separators, then verify original_bytes and original_sha256 before docker load. Never use text-mode concatenation.',
         'verification':'Every remote part streamed back and SHA256-matched to its exact original slice. Full original tar SHA rechecked before manifest creation. Folder and files private.'}
 atomic_write(manifest,result)
 with manifest.open('rb') as f:
  manifest_sha=hashlib.file_digest(f,'sha256').hexdigest()
 state.update(status='manifest-prepared-upload-pending',manifest=str(manifest),manifest_sha256=manifest_sha,updated_at=now())
 atomic_write(statepath,state)
 print(json.dumps({'status':state['status'],'manifest':str(manifest),'sha256':manifest_sha}))
else:
 assert state['status']=='manifest-prepared-upload-pending'
 remote=json.load(sys.stdin)
 assert remote['success'] and remote['id'] and remote['shared'] is False
 assert remote['parent_ids']==[state['parent_folder_id']]
 assert remote['file_name']==manifest.name and remote['bytes']==manifest.stat().st_size
 expected=json.loads(manifest.read_text())
 assert expected['parts']==parts and expected['original_sha256']==original_sha
 sha=hashlib.sha256();size=0
 with urllib.request.urlopen(remote['download_url'],timeout=30) as response:
  while True:
   block=response.read(1024*1024)
   if not block:break
   size+=len(block);assert size<=remote['bytes'];sha.update(block)
 assert size==remote['bytes'] and sha.hexdigest()==state['manifest_sha256']
 receipt={k:remote[k] for k in ['id','shared','parent_ids','file_name','bytes']}
 receipt.update(time=now(),sha256=sha.hexdigest(),remote_readback_match=True)
 atomic_write(base/'manifest-remote-verified.json',receipt)
 tombstone=Path(str(source)+'.DELETED.json')
 assert not tombstone.exists()
 before=shutil.disk_usage('.').free
 atomic_write(tombstone,{'time':now(),'path':str(source),'bytes':state['source_bytes'],'sha256':original_sha,
                       'reason':'Complete private137part Drive backup plus remote-readback verified manifest; original rehashed before deletion.',
                       'restore':{'manifest_drive_id':remote['id'],'parts_folder_id':state['parent_folder_id'],
                                  'local_manifest':str(manifest),'manifest_sha256':state['manifest_sha256'],
                                  'steps':expected['restoration']}})
 source.unlink()
 after=shutil.disk_usage('.').free
 state.update(status='complete-original-retired',delete_original=True,retired_at=now(),
              remote_manifest_id=remote['id'],source_tombstone=str(tombstone),free_gib_after=after/2**30)
 atomic_write(statepath,state)
 ledger=Path('outputs/cleanup/ledger.jsonl')
 with locked(ledger):
  with ledger.open('a') as f:
   f.write(json.dumps({'time':now(),'session':'P','freed_gib':max(0,after-before)/2**30,
                       'df_after_gib':after/2**30,'items':[str(source)],'receipt':str(statepath)})+'\n')
   f.flush();os.fsync(f.fileno())
 print(json.dumps({'status':state['status'],'retired':str(source),'remote_manifest_id':remote['id'],'free_gib':after/2**30}))

"""Fetch only immutable, checksum-pinned public base shards for one BEST bake."""
import datetime,hashlib,json,os,shutil,time,urllib.request
from pathlib import Path
root=Path('work/v21/p5-base-weights');root.mkdir(exist_ok=True)
source=json.loads(Path('work/v21/p5-base-source.json').read_text())
for row in source['files']:
 name=row['rfilename'];target=root/name;part=root/(name+'.partial')
 if target.exists():
  with target.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==row['lfs']['sha256']
  continue
 for attempt in range(1,4):
  offset=part.stat().st_size if part.exists() else 0
  assert shutil.disk_usage(root).free-(row['size']-offset)>60*2**30
  url='https://huggingface.co/Qwen/Qwen3.5-4B/resolve/'+source['revision']+'/'+name+'?download=true&lifemate='+str(time.time_ns())
  request=urllib.request.Request(url,headers={'Range':f'bytes={offset}-'} if offset else {})
  try:
   with urllib.request.urlopen(request,timeout=45) as response:
    if offset: assert response.status==206 and response.headers['Content-Range'].startswith(f'bytes {offset}-')
    else: assert response.status==200
    with part.open('ab' if offset else 'xb') as stream:
     while chunk:=response.read(8*1024*1024):
      stream.write(chunk);offset+=len(chunk)
      Path('work/v21/p5-download-status.json').write_text(json.dumps({'time':datetime.datetime.now().astimezone().isoformat(),'file':name,'bytes':offset,'total':row['size'],'attempt':attempt})+'\n')
     stream.flush();os.fsync(stream.fileno())
   assert part.stat().st_size==row['size']
   with part.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==row['lfs']['sha256']
   os.link(part,target);part.unlink();print(json.dumps({'file':name,'verified':True,'bytes':row['size']}),flush=True);break
  except Exception as error:
   print(json.dumps({'file':name,'attempt':attempt,'error_type':type(error).__name__,'retained_bytes':part.stat().st_size if part.exists() else 0}),flush=True)
   if attempt==3:raise
   time.sleep(2)
Path('work/v21/p5-base-download.json').write_text(json.dumps({'status':'complete','revision':source['revision'],'files':source['files']},indent=2)+'\n')
